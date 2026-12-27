// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: the transient profile option (docs/models/engine-sequence-api.md, user-drawn profile). The Case selector's Start-up and Shutdown get a Profile
   choice (Ramp, AEL measured, Table); Test T1 gets the same in its own card. The table is edited inline (t, pc, fuel, ox as a fraction of nominal or absolute), drawn,
   and can be filled from pasted or uploaded CSV text. The text goes to the server task `transient_profile` (parse and check, then run); no file path is ever sent.
   State: A.pf (Design, Case bar), C.pf.t (Test T1). cases.js asks C.pf for the task name, its parameters and whether a table still has to be run. */
(function (C) {
  const { q, qa, H, A, GL, wk, cap } = C, ST = C.STAGE;
  const seed = () => [['0', '0', '0', '0'], ['0.25', '1', '1', '1'], ['5', '1', '1', '1'], ['5.1', '0', '0', '0'], ['6', '0', '0', '0']].map(r => ({ t: r[0], pc: r[1], fuel: r[2], ox: r[3] }));
  const mk = () => ({ kind: null, rows: seed(), units: { pc: 'pc', fuel: 'fuel', ox: 'ox' }, on: { pc: true, fuel: true, ox: true }, applied: null, csv: '', msg: '' });
  const D = A.pf = mk(), P = C.pf = { s: D, t: mk() };
  const KINDS = [['ramp', 'Ramp'], ['ael', 'AEL measured'], ['table', 'Table']];
  const UN = { pc: [['pc', 'fraction'], ['pc_bar', 'bar(abs)']], fuel: [['fuel', 'fraction'], ['fuel_kg_s', 'kg/s']], ox: [['ox', 'fraction'], ['ox_kg_s', 'kg/s']] };
  const LAB = { pc: 'Chamber pressure', fuel: 'Fuel flow', ox: 'LOx flow' };
  const cfgKind = () => (engine.cfg && engine.cfg.transient && engine.cfg.transient.profile) || 'ramp';
  const kind = s => s.kind || cfgKind();
  P.kind = kind;
  P.custom = s => (kind(s) === 'table' ? !!s.applied : kind(s) !== cfgKind());
  P.hold = s => kind(s) === 'table' && cfgKind() !== 'table' && !s.applied;
  P.params = (s, stress) => (kind(s) === 'table' ? { columns: s.applied, run: true, stress: stress !== false } : { profile: kind(s), run: true, stress: stress !== false });

  /* the table as columns for the server; throws a plain message */
  const cols = s => {
    if (s.rows.length < 2) throw new Error('A table needs at least 2 rows.');
    const o = { t: s.rows.map((r, i) => { const v = num(r.t); if (!isNum(v)) throw new Error('Row ' + (i + 1) + ': the time is not a number.'); if (i && !(v > o_t(s, i - 1))) throw new Error('Row ' + (i + 1) + ': the time must be later than the row above.'); return v; }) };
    ['pc', 'fuel', 'ox'].forEach(k => { if (!s.on[k]) return; o[s.units[k]] = s.rows.map((r, i) => { const v = num(r[k]); if (!isNum(v)) throw new Error('Row ' + (i + 1) + ': ' + LAB[k] + ' is not a number.'); return v; }); });
    if (Object.keys(o).length < 2) throw new Error('Switch on at least one of pressure, fuel flow and LOx flow.');
    return o;
  };
  const o_t = (s, i) => num(s.rows[i].t);

  /* nominal values to draw absolute columns as fractions */
  const nominal = () => { const t = engine.s.t1, p = t && t.perf; return p ? { pc: p.pc / 1e5, fuel: p.mdot_fuel, ox: p.mdot_ox } : null; };
  const chart = (s, el) => {
    if (!el) return; let c; try { c = cols(s); } catch (e) { el.innerHTML = '<div class="hint">' + H(e.message) + '</div>'; return; }
    const n = nominal(), ser = [], C0 = { pc: '--mod', fuel: '--s1', ox: '--s4' };
    ['pc', 'fuel', 'ox'].forEach(k => { if (!s.on[k]) return; const key = s.units[k], abs = key !== k; if (abs && !n) return; ser.push({ n: LAB[k], c: C0[k], x: c.t, y: c[key].map(v => (abs ? v / n[k] : v)), w: 2, dash: k === 'ox' ? '5 4' : null }); });
    if (!ser.length) { el.innerHTML = ''; return; }
    C.chart(el, { h: 130, series: ser, xlo: c.t[0], xhi: c.t[c.t.length - 1], ylo: 0, unit: 'fraction of nominal', dec: 2, xlab: 'Time, s', right: 110, tipTitle: x => 't = ' + fmt(x, 2) + ' s' });
  };

  const panel = (s, id) => {
    const k = kind(s), has = engine.cfg && engine.cfg.transient && engine.cfg.transient.ael_file;
    let h = '<div class="pfp" data-pfs="' + id + '"><div class="pf-head"><span>' + wk('profile-table', 'Profile') + '</span><select data-pfk aria-label="Profile">' + KINDS.map(o => '<option value="' + o[0] + '"' + (o[0] === k ? ' selected' : '') + '>' + o[1] + (o[0] === cfgKind() ? ' (this design)' : '') + '</option>').join('') + '</select>'
      + '<span class="hint pf-note">' + (k === 'ramp' ? 'The design\'s ramp settings: LOx lead, pressure ramp, burn, shutdown ramp.' : k === 'ael' ? (has ? 'The measured AEL start-up and shutdown, normalised by its own mean over 2.0 to 4.5 s.' : 'This design has no AEL file in its transient block, so this profile cannot run.') : 'Your own table, linear between rows. Time zero and the first row are yours.') + '</span></div>';
    if (k === 'table') {
      h += '<table class="q pf-tb"><tr class="gh"><th>t, s</th>' + ['pc', 'fuel', 'ox'].map(c => '<th><label class="pf-on"><input type="checkbox" data-pfon="' + c + '"' + (s.on[c] ? ' checked' : '') + '> ' + LAB[c] + '</label> <select data-pfu="' + c + '" aria-label="' + LAB[c] + ' unit">' + UN[c].map(u => '<option value="' + u[0] + '"' + (u[0] === s.units[c] ? ' selected' : '') + '>' + u[1] + '</option>').join('') + '</select></th>').join('') + '<th></th></tr>'
        + s.rows.map((r, i) => '<tr data-pfi="' + i + '"><td><input data-pfc="t" inputmode="decimal" value="' + H(r.t) + '" aria-label="Time, row ' + (i + 1) + '"></td>' + ['pc', 'fuel', 'ox'].map(c => '<td><input data-pfc="' + c + '" inputmode="decimal"' + (s.on[c] ? '' : ' disabled') + ' value="' + H(r[c]) + '" aria-label="' + LAB[c] + ', row ' + (i + 1) + '"></td>').join('') + '<td><button class="bt sm" data-pfdel="' + i + '" title="Remove this row">Remove</button></td></tr>').join('') + '</table>'
        + '<div class="act"><button class="bt sm" data-pfadd>Add a row</button><button class="bt sm def" data-pfrun>Run the table</button><span class="hint" data-pfmsg>' + H(s.msg) + '</span></div><div class="pf-ch"></div>'
        + '<div class="sub2">' + wk('profile-table', 'CSV') + '</div><textarea class="pf-csv" data-pfcsv rows="4" placeholder="t,pc,fuel,ox&#10;0,0,0,0&#10;0.25,1,1,1" aria-label="CSV text">' + H(s.csv) + '</textarea>'
        + '<div class="act"><button class="bt sm" data-pfread>Read the pasted CSV</button><label class="bt sm pf-file">Load a CSV file<input type="file" data-pfup accept=".csv,.txt,text/csv,text/plain" hidden></label><span class="hint">Columns t and any of pc, pc_bar, fuel, fuel_kg_s, ox, ox_kg_s. Lines starting with # are comments. The server checks the text and returns the rows.</span></div>';
    } else if (id === 't') h += '<div class="act"><button class="bt sm def" data-pfrun>Run the profile</button><span class="hint" data-pfmsg>' + H(s.msg) + '</span></div>';
    return h + '</div>';
  };
  const redraw = id => { const host = id === 't' ? q('#t1Pf .pf-slot') : q('#pfPanel'); if (!host) return; const s = id === 't' ? P.t : D; host.innerHTML = panel(s, id); chart(s, q('.pf-ch', host)); };
  P.redraw = redraw;

  /* ---- Design: the Profile row under the case bar ---- */
  const showBar = () => {
    const cs = C.cases, on = cs && cs.transient() && A.mode === 'design' && !A.emb, cb = q('#casebar'); let b = q('#pfbar');
    if (!on || !cb) { if (b) b.hidden = true; return; }
    if (!b) { b = document.createElement('div'); b.id = 'pfbar'; b.className = 'pfbar'; b.innerHTML = '<div id="pfPanel"></div>'; cb.insertAdjacentElement('afterend', b); redraw('d'); }
    b.hidden = false;
  };
  const wrapBar = () => {
    const cs = C.cases; if (!cs) return; const bar0 = cs.bar;
    cs.bar = function (keep) {
      bar0.apply(this, arguments); showBar(); const b = q('#casebar'); if (!b || b.hidden) return;
      if (P.hold(D)) b.innerHTML = '<span class="cbl">' + H(A.cs) + '</span><span class="cbm" style="min-width:0">Profile: table. Fill it in below and press Run the table.</span>';
      else if (P.custom(D) && !cs.data() && cs.task() && cs.task().err && /AEL file/.test(cs.task().err)) { /* the error text from the server is already in the bar */ }
    };
  };
  wrapBar();
  const pick0 = C.cases && C.cases.pick; if (pick0) C.cases.pick = function (n) { const r = pick0.apply(this, arguments); setTimeout(() => { showBar(); redraw('d'); }, 0); return r; };

  /* ---- Test T1: a card with the same panel, its own run and results ---- */
  const TID = 'pf-t1';
  const t1Card = () => TM_().card('sec-prof', 'profile-table', 'Start-up and shutdown profile', 'ramp, AEL measured or a table, run on the frozen copy', '<div id="t1Pf"><div class="pf-slot"></div><div id="t1PfRes"></div></div>');
  const TM_ = () => C.TM;
  const rowS = (a, b, u, w) => '<tr><td class="sy">' + wk(w || 'transient', a) + '</td><td class="v"><b>' + b + '</b><u>' + (u || '') + '</u></td><td class="s s-solve">' + C.CHIPG.solve + '<span>Solve</span></td></tr>';
  const t1Res = () => {
    const el = q('#t1PfRes'); if (!el) return; const t = A.tk[TID];
    if (!t) { el.innerHTML = '<div class="hint">Choose a profile and run it. About 1 minute.</div>'; return; }
    if (t.busy) { el.innerHTML = C.progBox('transient_profile', 'Transient on the profile'); return; }
    if (t.err) { el.innerHTML = '<div class="banner bad">' + GL.fail + '<span>' + H(t.err) + '</span></div>'; return; }
    const d = t.d && t.d.run; if (!d) return; const s = d.summary, f = v => (isNum(v) ? fmt(v, 0) : '-');
    el.innerHTML = '<table class="q"><tr class="gh"><th colspan="3">Transient summary, ' + H(t.d.profile === 'table' ? 'table' : t.d.profile === 'ael' ? 'AEL measured' : 'ramp') + '</th></tr>' + [rowS('Hot wall at 95 % of steady after', fmt(s.t_Twg95_s, 2), 's'), rowS('Hot-wall peak', kd('T', s.Twg_peak_K, 0), ku('T')), rowS('Hot-wall overshoot', f(s.Twg_overshoot_K), ku('dT')), rowS('Coolant outlet at 95 % after', fmt(s.t_Tout95_s, 2), 's'), rowS('Peak closeout mismatch', f(s.closeout_mismatch_peak_K), ku('dT')), rowS('Hot wall after cut-off, highest', kd('T', s.post_cutoff_Twc_max_K, 0), ku('T')), rowS('Bulk boiling from', fmt(s.bulk_boiling_t_s, 2), 's')].join('') + '</table><div id="t1PfCh"></div><div id="t1PfCh2"></div>' + (d.flags || []).slice(0, 3).map(x => '<div class="hint">' + H(x) + '</div>').join('');
    C.chart(q('#t1PfCh'), { h: 150, series: [{ n: 'Hot wall', c: '--mod', x: d.t, y: d.T_wg_max, w: 2.2 }, { n: 'Coolant-side wall', c: '--s2', x: d.t, y: d.T_wc_max }, { n: 'Coolant outlet', c: '--s1', x: d.t, y: d.T_b_out }], unit: C.uT(), dec: 0, xlab: 'Time, s', right: 130, tipTitle: x => 't = ' + fmt(x, 2) + ' s' });
    C.chart(q('#t1PfCh2'), { h: 110, series: [{ n: 'Chamber pressure', c: '--mod', x: d.t, y: d.pc_n, w: 2 }, { n: 'Coolant flow', c: '--s1', x: d.t, y: d.mdot.map(v => v / Math.max(...d.mdot)), dash: '5 4' }], ylo: 0, dec: 2, right: 130, tipTitle: x => 't = ' + fmt(x, 2) + ' s' });
  };
  const hookT1 = () => {
    const TM = C.TM; if (!TM || !TM.nodes.T1 || TM.nodes.T1.__pf) return; const n = TM.nodes.T1; n.__pf = 1; const u0 = n.update, a0 = n.after;
    n.after = function () { a0.apply(this, arguments); mountT1(); };
    n.update = function () { u0.apply(this, arguments); mountT1(); t1Res(); };
  };
  const mountT1 = () => {
    if (!q('#sec-swap') || q('#sec-prof')) { const sl = q('#t1Pf .pf-slot'); if (sl && !sl.dataset.built) { sl.dataset.built = '1'; redraw('t'); } return; }
    q('#sec-swap').insertAdjacentHTML('afterend', t1Card()); const sl = q('#t1Pf .pf-slot'); sl.dataset.built = '1'; redraw('t'); t1Res();
  };
  hookT1();

  /* ---- events ---- */
  const stateOf = el => { const p = el.closest('.pfp'); return p ? (p.dataset.pfs === 't' ? P.t : D) : null; };
  const idOf = el => el.closest('.pfp').dataset.pfs;
  const msg = (el, m) => { const s = stateOf(el); s.msg = m; const e = q('[data-pfmsg]', el.closest('.pfp')); if (e) e.textContent = m; };
  const afterKind = id => { const cs = C.cases; if (id === 'd' && cs) { cs.ensure(); C.drawView(); cs.bar(); } };
  document.addEventListener('change', e => {
    const el = e.target; if (!el.closest) return; const s = stateOf(el); if (!s) return; const id = idOf(el);
    if (el.dataset.pfk !== undefined) { s.kind = el.value; redraw(id); afterKind(id); return; }
    if (el.dataset.pfon) { s.on[el.dataset.pfon] = el.checked; redraw(id); return; }
    if (el.dataset.pfu) { s.units[el.dataset.pfu] = el.value; redraw(id); return; }
    if (el.dataset.pfcsv !== undefined) { s.csv = el.value; return; }
    if (el.dataset.pfup !== undefined) { const f = el.files[0]; if (!f) return; el.value = ''; if (f.size > 200000) { msg(el, 'The file is over 200 kB.'); return; } const rd = new FileReader(); rd.onload = () => { s.csv = String(rd.result || ''); redraw(id); readCsv(s, id); }; rd.onerror = () => msg(el, 'The file could not be read.'); rd.readAsText(f); return; }
    if (el.dataset.pfc) { const tr = el.closest('tr[data-pfi]'); if (tr) { s.rows[+tr.dataset.pfi][el.dataset.pfc] = el.value.trim(); chart(s, q('.pf-ch', el.closest('.pfp'))); } }
  });
  document.addEventListener('input', e => { const el = e.target; if (el.dataset && el.dataset.pfc && el.closest) { const s = stateOf(el), tr = el.closest('tr[data-pfi]'); if (s && tr) s.rows[+tr.dataset.pfi][el.dataset.pfc] = el.value.trim(); } if (el.dataset && el.dataset.pfcsv !== undefined) { const s = stateOf(el); if (s) s.csv = el.value; } });
  const readCsv = (s, id) => {
    const host = q(id === 't' ? '#t1Pf .pfp' : '#pfPanel .pfp'); if (!s.csv.trim()) { if (host) { const m = q('[data-pfmsg]', host); if (m) m.textContent = 'Paste CSV text or load a file first.'; } return; }
    const t = C.task('pf-parse-' + id, 'transient_profile', { csv: s.csv }, { run: true, label: 'Read the profile CSV', stage: A.stage });
    const fin = () => { const cur = A.tk['pf-parse-' + id]; const m = host && q('[data-pfmsg]', host); if (!cur || cur.busy) { setTimeout(fin, 250); return; } if (cur.err) { s.msg = cur.err; redraw(id); return; }
      const c = cur.d.columns; ['pc', 'fuel', 'ox'].forEach(k => { const key = Object.keys(c).find(n => (n === k || n === k + '_bar' || n === k + '_kg_s') && n !== 't'); s.on[k] = !!key; if (key) s.units[k] = key; });
      s.rows = c.t.map((t, i) => { const r = { t: String(t) }; ['pc', 'fuel', 'ox'].forEach(k => { r[k] = s.on[k] ? String(c[s.units[k]][i]) : '0'; }); return r; }); s.msg = cur.d.rows + ' rows read, ' + fmt(cur.d.t_start, 2) + ' to ' + fmt(cur.d.t_end, 2) + ' s.'; redraw(id); };
    if (t) setTimeout(fin, 120);
  };
  document.addEventListener('click', e => {
    const el = e.target; if (!el.closest) return; const pp = el.closest('.pfp'); if (!pp) return; const s = stateOf(el), id = idOf(el);
    if (el.closest('[data-pfadd]')) { const last = s.rows[s.rows.length - 1] || { t: '0', pc: '0', fuel: '0', ox: '0' }; s.rows.push({ t: String(+(num(last.t) + 1).toFixed(3)), pc: last.pc, fuel: last.fuel, ox: last.ox }); redraw(id); return; }
    const dl = el.closest('[data-pfdel]'); if (dl) { if (s.rows.length > 2) { s.rows.splice(+dl.dataset.pfdel, 1); redraw(id); } else msg(el, 'A table needs at least 2 rows.'); return; }
    if (el.closest('[data-pfread]')) { readCsv(s, id); return; }
    if (el.closest('[data-pfrun]')) {
      try { if (kind(s) === 'table') s.applied = cols(s); } catch (er) { msg(el, er.message); return; } msg(el, '');
      if (id === 'd') { const cs = C.cases; delete A.tk['cs-tr']; cs.ensure(); cs.bar(); C.log('Case: ' + A.cs + ', profile ' + kind(s) + '.'); }
      else { C.task(TID, 'transient_profile', P.params(s, false), { run: true, label: 'Start-up and shutdown profile', stage: A.stage }); t1Res(); }
    }
  });
  const tick = setInterval(() => { const t = A.tk[TID]; if (t && t.busy && q('#t1PfRes')) t1Res(); }, 700);
  const pr = C.pageRefresh; C.pageRefresh = f => { pr(f); setTimeout(() => { if (A.mode === 'test' && A.node === 'T1') { mountT1(); t1Res(); } }, 80); };
  engine.on('load', () => { D.kind = null; D.applied = null; P.t.kind = null; P.t.applied = null; });
})(CAE);
