// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: Results > Outside results. The result file of an outside CFD, FE or test program beside the prediction for the design on screen
   (bsep_sim/validation/outside.py, docs/models/outside-results.md). Every number and verdict comes from the server, the page only shows them. */
(function (root) {
  const C = root.CAE; if (!C || typeof document === 'undefined') return;
  const { q, H, GL, A } = C, PAGE = 'r:outside', MAX = 20e6;
  const S = A.outside = { form: null, formKey: '', formErr: '', kind: 'coolant', files: {}, out: null, key: '', err: '', busy: '' };
  const MARK = { pass: 'pass', FAIL: 'fail', 'NOT CHECKED': 'warn' }, isResult = n => /\.(ya?ml|json)$/i.test(n);
  const main = () => Object.keys(S.files).find(isResult), body = () => ({ config: engine.noFault(engine.cfg), states: engine.body().states });
  const g5 = v => (typeof v !== 'number' || !isFinite(v) ? '-' : String(+v.toPrecision(5))), pct = v => (typeof v !== 'number' || !isFinite(v) ? '-' : (v > 0 ? '+' : '') + (100 * v).toFixed(2) + ' %');
  const state = s => '<span class="tm-st">' + GL[MARK[s]] + '<span>' + H(s) + '</span></span>';
  const table = (head, rows) => '<div class="tm-scroll" style="overflow-x:auto"><table class="dt"><thead><tr>' + head.map(h => '<th>' + h + '</th>').join('') + '</tr></thead><tbody>' + rows.map(r => '<tr>' + r.map(c => '<td style="white-space:normal">' + c + '</td>').join('') + '</tr>').join('') + '</tbody></table></div>';
  const bad = t => '<div class="banner bad">' + GL.fail + '<span>' + H(t) + '</span></div>';
  const redraw = () => { if (A.emb && A.emb.page === PAGE) C.resRender(); };

  /* kinds, quantities, the key of this design and an example file for each kind */
  const readForm = async () => {
    const key = engine.key(); if (S.formKey === key) return; S.formKey = key; S.formErr = '';
    try { S.form = await api('POST', '/api/task/outside_form', body()); } catch (e) { S.form = null; S.formErr = e.message; } redraw();
  };
  const compare = async record => {
    const name = main(); if (!name || S.busy) return; const tables = Object.assign({}, S.files); delete tables[name];
    S.busy = 'Working out the prediction' + (/kind:\s*plume|"kind":\s*"plume"/.test(S.files[name]) ? ', about three minutes for a plume' : ''); S.err = ''; redraw();
    const key = engine.key();
    try { S.out = await api('POST', '/api/upload/outside', Object.assign(body(), { params: { text: S.files[name], tables, record } })); S.key = key; if (record) C.log('Kept the comparison "' + S.out.name + '" in data/verification/outside.', 'k'); }
    catch (e) { S.err = e.message; if (!record) S.out = null; }
    S.busy = ''; redraw();
  };

  const loadCard = () => {
    const f = S.form, k = f && f.kinds[S.kind], names = Object.keys(S.files), name = main();
    const pick = f ? '<div class="act"><label>Kind <select data-out="kind">' + Object.keys(f.kinds).map(x => '<option' + (x === S.kind ? ' selected' : '') + '>' + H(x) + '</option>').join('') + '</select></label><button class="bt sm" id="outTpl">Download the example file for this design</button></div>'
      + '<details id="outQ"><summary>What a ' + H(S.kind) + ' file can hold</summary>' + table(['Quantity', 'Unit', 'What the value has to be'], Object.entries(k.quantities).map(([n, v]) => ['<b>' + H(n) + '</b>' + (v.along_x ? ', along x' : ''), H(v.unit), H(v.meaning)])) + '</details>' : S.formErr ? bad(S.formErr) : C.waitBox('Reading the kinds', 'lines');
    return C.card('out-load', 'fig-import-overlay', 'Outside result', 'CFD, FE or test results beside the prediction for this design',
      pick + '<div class="hint">Fill in the example file, then choose it here with any tables it names (CSV, OpenFOAM .dat, Fluent .out or Abaqus .rpt). They can be chosen together or one after the other.</div>'
      + '<div class="act"><label class="bt sm" for="outFile" tabindex="0">Choose files</label><input type="file" id="outFile" multiple accept=".yaml,.yml,.json,.csv,.txt,.dat,.out,.rpt,.xy" hidden>'
      + '<button class="bt sm def" id="outGo"' + (name && !S.busy ? '' : ' disabled') + '>Compare</button>' + (names.length ? '<button class="bt sm" id="outClr">Clear</button>' : '') + '</div>'
      + (names.length ? '<div class="hint">' + names.map(n => H(n) + (n === name ? ' (result file)' : '')).join(', ') + (name ? '' : '. A result file (.yaml or .json) is still needed') + '.</div>' : '')
      + (S.busy ? '<div class="hint">' + GL.running + ' ' + H(S.busy) + '</div>' : '') + (S.err ? bad(S.err) : ''));
  };
  const verdictCard = () => {
    const d = S.out; if (!d) return '';
    const n = s => d.checks.filter(c => c.status === s).length, g = MARK[d.status], stale = S.key !== engine.key();
    const rows = d.rows.map(r => ['<b>' + H(r.label) + '</b><div class="hint">' + H(r.meaning) + '</div>', r.points === undefined ? g5(r.value) : r.points + ' points', r.low === undefined ? (r.points === undefined ? 'none' : 'along x') : r.low === r.high ? g5(r.low) : g5(r.low) + ' to ' + g5(r.high), pct(r.difference) + (r.mean_difference === undefined ? '' : '<div class="hint">mean ' + pct(r.mean_difference) + '</div>'), H(r.unit), H(r.model || '-')]);
    return C.card('out-verdict', 'fig-import-overlay', 'Verdict', H(d.name) + ', ' + H(d.source.program) + (d.measured ? ', measured' : '') + ', limits set by ' + H(d.limits_set_by || 'nobody named'),
      (stale ? '<div class="hint">Inputs changed since this comparison. Compare again for the design on screen.</div>' : '')
      + '<div class="banner' + (g === 'fail' ? ' bad' : g === 'pass' ? ' tm-frame' : '') + '">' + GL[g] + '<span><b>' + H(d.status) + '</b>: ' + n('pass') + ' of ' + d.checks.length + ' checks pass, ' + n('FAIL') + ' FAIL, ' + n('NOT CHECKED') + ' NOT CHECKED.</span></div>'
      + table(['Check', 'Difference', 'Limit', 'Verdict', 'Reason'], d.checks.map(c => [H(c.name), pct(c.value), c.limit == null ? 'none' : +(100 * c.limit).toPrecision(3) + ' %', state(c.status),
        H(c.why || (c.status === 'pass' ? 'the difference is within the limit' : 'the difference is beyond the limit'))]))
      + d.rows.filter(r => r.warning).map(r => '<div class="banner">' + GL.warn + '<span>' + H(r.label) + ': ' + H(r.warning) + '</span></div>').join('')
      + table(['Quantity', 'Result', 'Predicted', 'Difference', 'Unit', 'Model of the prediction'], rows)
      + d.rows.filter(r => r.points !== undefined).map(r => '<div class="hint">' + H(r.label) + ': ' + r.points + ' points cover ' + Math.round(100 * r.coverage) + ' % of x = ' + g5(r.x_from) + ' to ' + g5(r.x_to) + ' m, ' + Math.round(100 * r.share_of_wall) + ' % of the calculated wall, ' + r.outside_range + ' points outside it.</div>').join('')
      + '<div class="act"><button class="bt sm" id="outRep">Download the report</button><button class="bt sm" id="outJson">Download as JSON</button><button class="bt sm" id="outRec"' + (d.recorded || stale || S.busy ? ' disabled' : '') + ' title="Writes data/verification/outside/' + H(d.name) + '.json, a row of the verification registry">' + (d.recorded ? 'Kept for the registry' : 'Keep for the registry') + '</button></div>');
  };
  /* one card of charts for each quantity along x: the two curves and their difference */
  const SCALE = u => (u === 'K' ? { f: v => KIND.T.to(v), u: ku('T') } : u === 'Pa' ? { f: v => v / 1e6, u: 'MPa' } : u === 'W/m2' ? { f: v => v / 1e6, u: 'MW/m²' } : u === 'W/m2K' ? { f: v => v / 1e3, u: 'kW/m²K' } : { f: v => v, u });
  const curveCards = () => ((S.out && S.out.curves) || []).map((c, i) => C.card('out-c' + i, 'fig-import-overlay', H(c.label) + ' along the engine', 'imported and predicted', '<div id="outC' + i + '"></div>' + (c.difference ? '<div id="outD' + i + '"></div>' : '<div class="empty">No prediction to compare with, so there is no difference.</div>'))).join('');
  const draw = () => ((S.out && S.out.curves) || []).forEach((c, i) => {
    const s = SCALE(c.unit), mm = a => a.map(v => 1e3 * v), y = a => a.map(v => (v == null ? null : s.f(v))), ser = [{ n: 'Imported', c: '--k2', x: mm(c.x), y: y(c.y), dash: '5 3', w: 2 }];
    if (c.px) ser.unshift({ n: 'Predicted', c: '--k1', x: mm(c.px), y: y(c.py), w: 2 });
    const all = [].concat(...ser.map(a => a.x)), xlo = Math.min(...all), xhi = Math.max(...all), o = { xlo, xhi, right: 90, tipTitle: x => 'x ' + C.mmT(x, 1) };
    C.chart(q('#outC' + i), Object.assign({ h: 210, series: ser, unit: s.u, xlab: c.difference ? null : 'x, mm (throat at 0)' }, o));
    if (c.difference) C.chart(q('#outD' + i), Object.assign({ h: 130, series: [{ n: 'Difference', c: '--k3', x: mm(c.x), y: c.difference.map(v => (v == null ? null : 100 * v)), w: 2 }], unit: '%', dec: 1, xlab: 'x, mm (throat at 0)' }, o));
  });

  const wire = () => {
    const on = (id, f) => { const e = q(id); if (e) e.onclick = f; };
    const k = q('[data-out="kind"]'); if (k) k.onchange = () => { S.kind = k.value; k.blur(); redraw(); };
    const f = q('#outFile'); if (f) f.onchange = async () => {
      const got = [...f.files]; if (!got.length) return; S.err = '';
      if (got.reduce((s, x) => s + x.size, 0) + Object.values(S.files).reduce((s, x) => s + x.length, 0) > MAX) { S.err = 'The files are larger than ' + MAX / 1e6 + ' MB together.'; redraw(); return; }
      if (got.some(x => isResult(x.name))) Object.keys(S.files).filter(isResult).forEach(n => delete S.files[n]);      // one result file at a time
      for (const x of got) S.files[x.name] = await x.text();
      S.out = null; redraw(); compare(false);
    };
    on('#outGo', () => compare(false)); on('#outRec', () => compare(true));
    on('#outClr', () => { S.files = {}; S.out = null; S.err = ''; redraw(); });
    on('#outTpl', async () => { await readForm(); if (S.form) saveText(S.form.kinds[S.kind].example, 'outside_' + S.kind + '.yaml', 'text/yaml'); });
    on('#outRep', () => saveText(S.out.report + '\n', 'outside_' + S.out.name + '.txt', 'text/plain'));
    on('#outJson', () => { const d = Object.assign({}, S.out); ['task', 'recorded', 'report', 'curves', 'timing_ms'].forEach(x => delete d[x]); saveText(JSON.stringify(d, null, 1) + '\n', 'outside_' + d.name + '.json', 'application/json'); });
  };
  C.resPage(PAGE, 'Results: Outside results', () => { readForm(); const open = q('#outQ') && q('#outQ').open; return { html: loadCard() + verdictCard() + curveCards(), draw, wire: () => { wire(); if (open) q('#outQ').open = true; } }; }, 'cooling');
  const at = C.STATE.RESULTS.findIndex(x => x.id === 'R.2d'); C.STATE.RESULTS.splice(at + 1, 0, { id: 'R.2e', label: 'Outside results', emb: PAGE });
})(typeof window !== 'undefined' ? window : globalThis);
