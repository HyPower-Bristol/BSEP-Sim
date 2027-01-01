// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: Results > Solver runs. The long calculations in one place: CFD cases run by OpenFOAM (server/cfd_jobs.py, docs/models/openfoam-runner.md) and the
   finite-element checks of the wall that the app runs itself. The run on the screen comes first (state, picture, CFD beside the 1-D or exact answer), then its
   histories, the list of runs and a new run. A CFD run is a folder with its own process: it goes on when this page or the app is closed. */
(function (root) {
  /* ---- pure part, tested in node (tests/test_solver_runs.py) ---- */
  const WORD = { written: ['idle', 'Written, not started'], starting: ['running', 'Starting'], queued: ['running', 'Queued'], running: ['running', 'Running'], stopped: ['warn', 'Stopped'], finished: ['pass', 'Finished'], failed: ['fail', 'Failed'], interrupted: ['warn', 'Interrupted'] };
  const CHECK = { swing_200_max: 'Change of the stub flows over the last 200 iterations', halves_flow_max: 'Stub flows, last half of the window against the first', halves_port_total: 'Inlet pressure, last half against the first', exit_head_over_q: 'Exit loss over the dynamic pressure of a stub',
    open_to_exit_static: 'Pressure from the stub opening to the exit', stub_flow_worst: 'Stub flow, largest difference from 1-D', port_total_over_1d: 'Inlet pressure above 1-D',
    mass_flow_averaged_long_enough: 'Mass flow, last quarter of the run against the one before', thrust_averaged_long_enough: 'Thrust, last quarter of the run against the one before', mass_flow_against_2_d: 'Mass flow, difference from the 2-D solver', vacuum_thrust_against_2_d: 'Thrust in vacuum, difference from the 2-D solver', mesh_change: 'Change to a finer mesh' };
  const live = s => s === 'running' || s === 'starting' || s === 'queued';
  const g4 = v => (typeof v !== 'number' || !isFinite(v) ? '-' : v === 0 ? '0' : Math.abs(v) < 1e-3 || Math.abs(v) >= 1e5 ? v.toExponential(2) : String(+v.toPrecision(4)));
  const words = k => { const t = String(k).replace(/_/g, ' '); return t[0].toUpperCase() + t.slice(1); };
  const span = a => (Array.isArray(a) ? (g4(a[0]) === g4(a[1]) ? g4(a[0]) : g4(Math.min(...a)) + ' to ' + g4(Math.max(...a))) : g4(a));
  const time = s => { if (typeof s !== 'number' || !isFinite(s)) return ''; if (s < 90) return Math.round(s) + ' s'; if (s < 5400) return Math.round(s / 60) + ' min'; return (s / 3600).toFixed(1) + ' h'; };
  const P = {
    live, time, words,
    state: j => (j.solver_alone ? ['warn', 'Running without its runner'] : WORD[j.state] || ['idle', words(j.state)]),
    frac: j => (j.end > 0 ? Math.max(0, Math.min(1, (j.time || 0) / j.end)) : 0),
    /* one line about the progress. A case that is not solving yet says which program works on it. */
    line: j => [j.state === 'running' && j.stage && !/Foam$/.test(j.stage) ? 'Making the mesh (' + j.stage + ')' : (j.end ? (j.dt && j.dt < 1 ? (+(j.time || 0).toPrecision(3)) + ' of ' + (+j.end.toPrecision(3)) + ' s of flow' : Math.round(j.time || 0).toLocaleString('en-GB') + ' of ' + Math.round(j.end).toLocaleString('en-GB') + ' iterations') : ''),
      j.state === 'running' && j.seconds_left > 0 ? 'about ' + time(j.seconds_left) + ' left' : '', j.converged ? 'the solver met its residual limits' : j.state === 'finished' && !(j.dt < 1) && j.converged === false ? 'the solver did not meet its residual limits' : ''].filter(Boolean).join(', '),
    why: t => ({ 'stop request': 'Stopped by hand.', 'time limit': 'Stopped at the time limit.' }[t] || P.words(t) + '.'),
    missing: t => { const m = String(t).replace(/ in \S*[\\/]\S*?(?=[:,]|$)/, ''); return m[0].toUpperCase() + m.slice(1) + (/[.!?]$/.test(m) ? '' : '.'); },      /* without the folder on this computer */
    /* the answer of the CFD beside the 1-D or exact one: [quantity, CFD, 1-D or exact, unit kind]. Pressures in Pa. */
    compare: r => {
      if (!r) return []; const out = [], p = Array.isArray(r.prediction) ? r.prediction : null, both = k => (p ? [Math.min(...p.map(c => c[k])), Math.max(...p.map(c => c[k]))] : null);
      if (typeof r.f_re === 'number') out.push(['Friction factor times Reynolds number', r.f_re, r.f_re_exact, '']);
      if (typeof r.porous_error === 'number') out.push(['Drop of the porous block over the exact one', 1 + r.porous_error, 1, '']);
      if (p) { out.push(['Lowest stub flow over the mean', r.min_over_mean, both('min_over_mean'), ''], ['Highest stub flow over the mean', r.max_over_mean, both('max_over_mean'), ''], ['Inlet pressure, total', r.port_total, both('port_total'), 'P'], ['Pressure from the ring to the exit', r.node_minus_exit_static, both('node_minus_exit_static'), 'P']); }
      if (typeof r.mdot_2d === 'number') out.push(['Mass flow', r.mdot, r.mdot_2d, 'M'], ['Thrust in vacuum', r.thrust_vac, r.thrust_vac_2d, 'F']);
      const h = r.prediction && r.prediction.cases;      /* the built-in fuel manifold: the app's ring model and the passage by hand */
      if (r.hole_pressure && h) { const range = k => [Math.min(...h.map(c => c[k])), Math.max(...h.map(c => c[k]))]; out.push(['Pressure from the channels to the passage ends', r.dp, range('dp'), 'P'], ['Channel flow spread over the mean', r.spread, range('spread'), '']); }
      const m = r.march || {};      /* gas side and coolant runs, beside the 1-D march */
      if (typeof r.q_throat === 'number') out.push(['Mass flow', r.mdot, r.mdot_1d, 'M'], ['Heat flux at the throat, MW/m\u00b2', r.q_throat / 1e6, m.q_throat / 1e6, ''], ['Highest heat flux, MW/m\u00b2', r.q_max / 1e6, m.q_max / 1e6, '']);
      if (typeof r.T_hot_max === 'number') out.push(['Highest hot-wall temperature', r.T_hot_max, m.T_hot_max, 'T'], ['Coolant pressure drop', r.dp, m.dp, 'P'], ['Coolant outlet temperature', r.T_out, m.T_out, 'T'], ['Heat of the circuit, kW', r.heat / 1e3, m.heat / 1e3, '']);
      if (typeof r.dp_pa === 'number') out.push(['Pressure drop of the passage', r.dp_pa, r.sizing_dp_pa, 'P'], ['Discharge coefficient on the open area', r.cd_flow_area, r.sizing_cd_flow_area, '']);
      return out.filter(x => typeof x[1] === 'number');
    },
    /* the checks of a run: { label, value, limit, st } with st pass, fail, warn (NOT CHECKED) or idle (no limit is held) */
    checks: r => Object.entries((r && r.checks) || {}).map(([k, c]) => ({ label: CHECK[k] || words(k), value: span(c.value), limit: c.limit == null ? '' : Array.isArray(c.limit) ? span(c.limit) : '\u2264 ' + g4(c.limit), st: P.judge(c)[0], word: P.judge(c)[1] })),
    /* a check counts as passed only with a limit, a number and the word pass. A status nobody knows is not checked. */
    judge: c => (c.limit == null && c.status !== 'NOT CHECKED' ? ['idle', 'No limit held'] : [].concat(c.value).some(v => typeof v !== 'number' || !isFinite(v)) ? ['warn', 'NOT CHECKED'] : { pass: ['pass', 'Within'], fail: ['fail', 'Outside'] }[c.status] || ['warn', 'NOT CHECKED']),
    against: r => (r && typeof r.mdot_2d === 'number' ? '2-D' : r && (r.prediction || r.march || r.sizing_dp_pa) ? '1-D' : 'Exact'),
    /* why a check was not made, each reason once */
    whys: r => [...new Set(Object.values((r && r.checks) || {}).filter(c => c.status === 'NOT CHECKED' && c.why).map(c => c.why))],
    /* what the form asks for with a part of the engine. A server that does not say so has rings only */
    asks: (kinds, kind, d) => { const k = (kinds || []).find(x => x.kind === kind) || {}; return { cells: P.words(k.cells || 'cells across the ring'), n: k.cells_across || d.cells_across, iterations: k.iterations === undefined ? d.iterations : k.iterations }; },
    /* the verdict of the whole run, for the list and the head of the page. A run that cannot be judged never reads as good. */
    verdict: r => { if (!r) return null; const c = P.checks(r); if (r.not_checked) return ['warn', 'NOT CHECKED: ' + r.not_checked]; if (!c.some(x => x.st !== 'idle')) return ['idle', 'No limits are held for this case']; const bad = c.filter(x => x.st === 'fail').length, open_ = c.filter(x => x.st === 'warn').length; return bad ? ['fail', bad + ' of ' + c.length + ' checks outside'] : open_ ? ['warn', open_ + ' of ' + c.length + ' checks NOT CHECKED'] : ['pass', 'Checks within their limits']; },
    /* the state of a run in the list: a finished one shows the verdict of its results (j.verdict, from the server) */
    listed: j => { const s = P.state(j), v = j.state === 'finished' && !j.solver_alone ? j.verdict : null; return !v ? s : v.error ? ['warn', 'Finished, no results'] : v.not_checked ? ['warn', 'Finished, NOT CHECKED'] : v.failed ? ['fail', 'Finished, ' + v.failed + ' of ' + v.total + ' checks outside'] : v.open ? ['warn', 'Finished, ' + v.open + ' of ' + v.total + ' NOT CHECKED'] : v.passed ? s : ['idle', 'Finished, no limits held']; },
    /* the watched quantities, one chart for each: a flow ratio and a pressure do not share an axis */
    groups: series => { const out = []; (series || []).forEach(x => { const u = x.unit && x.unit !== '-' ? x.unit : ''; let g = out.find(y => y.quantity === x.quantity && y.unit === u); if (!g) out.push(g = { quantity: x.quantity, unit: u, series: [] }); g.series.push(x); }); return out; },
    /* the axis under the charts: iterations, or for a case solved in time the flow time in a unit that gives readable numbers over the whole run */
    axis: j => { const t = j && j.dt < 1, e = t ? j.end : 0, [k, u] = !t ? [1, ''] : e < 0.01 ? [1e6, '\u00b5s'] : e < 1 ? [1e3, 'ms'] : [1, 's']; return { k, lab: t ? 'Flow time, ' + u : 'Iteration', tip: x => (t ? 'Flow time ' + +x.toPrecision(4) + ' ' + u : 'Iteration ' + Math.round(x)) }; },
    /* residuals on a log scale: powers of ten, a zero or a gap is left out */
    logs: a => a.map(v => (typeof v === 'number' && v > 0 ? Math.log10(v) : NaN))
  };
  if (typeof module !== 'undefined' && module.exports) { module.exports = P; return; }

  const C = root.CAE, { q, qa, H, GL, A, cap } = C, PAGE = 'r:runs';
  const FE = [['three_fires', 'Three fires of the wall, finite elements', 'about 2 min', 'structure', 'sec-fires'], ['wall2d', 'Wall section at the hottest station, finite elements', 'about 10 s', 'structure', 'sec-fe']];
  const S = A.runs = { over: null, cases: null, list: null, sel: ls.get('Run', '') || null, job: null, hist: null, res: null, resErr: '', plane: 'p', at: 0, form: { src: '', nprocs: '', hours: '', where: 'local', cells: '', iters: '' }, pred: null, msg: '', err: '', busy: '', log: null };
  const on = () => A.emb && A.emb.page === PAGE && A.tab === 'results' && A.mode === 'design', get = u => api('GET', '/api/cfd' + u), post = (u, b) => api('POST', '/api/cfd' + u, b || {});
  const when = s => { if (!s) return ''; const d = new Date(s * 1000), z = n => String(n).padStart(2, '0'); return d.getFullYear() + '-' + z(d.getMonth() + 1) + '-' + z(d.getDate()) + ' ' + z(d.getHours()) + ':' + z(d.getMinutes()); };
  const glyph = g => GL[g] || GL.idle, title = n => { const c = (S.cases || []).find(x => x.name === n); const k = ((S.over || {}).engine_kinds || []).find(x => x.kind === n); return c ? c.title : k ? k.title : P.words(n); };
  const row = cells => '<tr>' + cells.map((c, i) => '<td class="' + (i === 0 ? 'sy' : i === cells.length - 1 && cells.length > 3 ? 'tm-st' : 'v') + '">' + c + '</td>').join('') + '</tr>';
  const press = v => C.valueText(v / 1e5, 3, 'bar'), val = (v, k) => (Array.isArray(v) ? (Math.abs(v[0] - v[1]) < 1e-3 * Math.abs(v[1] || 1) ? val(v[0], k) : val(v[0], k).replace(k === 'P' ? /\s\S+$/ : /$^/, '') + ' to ' + val(v[1], k)) : typeof v !== 'number' ? '-' : k === 'P' ? press(v) : k === 'M' ? kd('M', v, 4) + ' ' + ku('M') : k === 'T' ? kd('T', v, 0) + ' ' + ku('T') : k === 'F' ? kd('F', v, 0) + ' ' + ku('F') : fmt(v, 4));

  /* ---- the run on the screen ---- */
  const headHTML = () => {
    const j = S.job; if (!j) return '<div class="empty">' + (S.list && !S.list.length ? 'No run yet. Start one below.' : S.sel ? 'Reading the run' : 'Pick a run in the list.') + '</div>';
    const st = P.state(j), v = j.state === 'finished' ? P.verdict(S.res) || (S.resErr ? ['warn', 'NOT CHECKED: no results'] : null) : null;
    return '<div class="rn-h"><b>' + H(title(j.name)) + '</b><span class="vd ' + st[0] + '">' + glyph(st[0]) + st[1] + '</span>' + (v ? '<span class="vd ' + v[0] + '">' + glyph(v[0]) + H(v[1]) + '</span>' : '')
      + '<span class="sp"></span>' + (j.can_stop ? '<button class="bt sm" data-rn="stop">Stop and keep</button>' : '') + (j.can_start ? '<button class="bt sm def" data-rn="start">' + (j.state === 'written' ? 'Start' : 'Resume') + '</button>' : '') + '<a class="bt sm" href="/api/cfd/jobs/' + encodeURIComponent(j.id) + '/case.zip" download>Input files</a>' + (j.state === 'finished' && S.res && ['q_throat', 'T_hot_max', 'dp_pa'].some(k => k in S.res) ? '<a class="bt sm" href="/api/cfd/jobs/' + encodeURIComponent(j.id) + '/outside.zip" download>Result file for Outside results</a>' : '') + '</div>'
      + '<div class="rn-bar" role="progressbar" aria-valuemin="0" aria-valuemax="100" aria-valuenow="' + Math.round(P.frac(j) * 100) + '"><i style="width:' + (P.frac(j) * 100).toFixed(1) + '%"></i></div>'
      + '<div class="hint">' + H([P.line(j), fmt(j.cells) + ' cells', j.nprocs ? j.nprocs + (j.nprocs === 1 ? ' process' : ' processes') : '', j.peak_rss_gb ? fmt(j.peak_rss_gb, 1) + ' GB' : '', j.solver_seconds ? P.time(j.solver_seconds) + ' of solver time' : ''].filter(Boolean).join(', ')) + '.' + (j.url ? ' <a href="' + H(j.url) + '" target="_blank" rel="noopener">Run on GitHub</a>' : '') + '</div>'
      + (j.error ? '<div class="banner bad">' + GL.fail + '<span>' + H(j.error) + '</span></div>' : '') + (j.stop_reason && j.state !== 'finished' ? '<div class="hint">' + H(P.why(j.stop_reason)) + '</div>' : '');
  };
  const picHTML = () => {
    const j = S.job; if (!j) return ''; const ps = j.planes || []; if (!ps.length) return '<div class="empty">' + (P.live(j.state) ? 'The first picture comes when the solver writes its fields.' : 'This run has written no fields.') + '</div>';
    const p = ps.find(x => x.name === S.planeName) || ps[0];
    return (ps.length > 1 ? '<div class="seg" data-rnplane="1">' + ps.map(x => '<button data-v="' + H(x.name) + '" class="' + (x === p ? 'on' : '') + '">' + H(x.title) + '</button>').join('') + '</div>' : '') + '<div class="rn-pic" data-rnpic="' + H(p.name) + '"><div class="empty">Reading the picture.</div></div><div class="hint">' + H(p.title) + '. <a href="/api/cfd/jobs/' + encodeURIComponent(j.id) + '/fields/' + encodeURIComponent(p.name) + '?format=png" download="' + H(j.id + '-' + p.name) + '.png">PNG</a></div>';
  };
  /* the fields of the plane on the screen, read again when the solver has written new ones. A quantity has a plot of its own, and a new time keeps its zoom */
  const DISP = { p: () => ({ unit: ku('P'), disp: v => KIND.P.to(v * 1e5) }), temperature: () => ({ unit: ku('T'), disp: KIND.T.to, map: 'heat', dec: 0 }) };
  const drawPic = async () => {
    const h = q('#rnPic [data-rnpic]'); if (!h || !S.job) return; const id = S.sel, key = [id, h.dataset.rnpic, S.picAt].join('|'); let d = S.fld && S.fld.key === key ? S.fld.d : null;
    if (!d) { if (S.fldBusy === key) return; S.fldBusy = key; try { d = await get('/jobs/' + encodeURIComponent(id) + '/fields/' + encodeURIComponent(h.dataset.rnpic)); S.fld = { key, d }; } catch (e) { if (h.isConnected && !h._plots) h.innerHTML = '<div class="empty">The first picture comes when the solver writes its fields.</div>'; } S.fldBusy = null; if (!d || !h.isConnected || S.sel !== id) return; }
    const qs = Object.entries(d.quantities), a = C.ends(d.x), b = C.ends(d.y), wide = (a[1] - a[0]) / ((b[1] - b[0]) || 1), ax = d.labels.map(t => t.replace(', mm', '')), now = [key, JSON.stringify(U), A.cmap, C.NB(), h.clientWidth].join('|'); if (h._now === now) return; h._now = now;
    if (!h._plots) { h._plots = true; h.innerHTML = '<div class="fpics">' + qs.map(([k, o]) => '<figure class="' + (qs.length > 1 && wide < 2.5 ? 'half' : '') + '"><figcaption>' + H(P.words(o.label)) + '</figcaption><div data-rnq="' + H(k) + '"></div></figure>').join('') + '</div>'; }
    qs.forEach(([k, o]) => { const e = h.querySelector('[data-rnq="' + k + '"]'), r = o.range || []; if (!e) return; C.fieldPlot(e, Object.assign({ x: d.x, y: d.y, tri: d.triangles, v: d[k], lo: r[0], hi: r[1], name: k === 'p' ? 'Pressure' : P.words(k), unit: o.unit, map: 'field', marks: qs.length === 1, xname: ax[0], yname: ax[1], h: Math.round(Math.max(170, Math.min(420, (e.clientWidth - 148) / wide + 46))), aria: P.words(o.label) }, DISP[k] ? DISP[k]() : {})); });
  };
  const tabHTML = () => {
    const j = S.job, r = S.res; if (!j) return ''; if (!r) return '<div class="empty">' + H(S.resErr || (P.live(j.state) ? 'The comparison comes with the first results.' : 'No results yet.')) + '</div>';
    const cmp = P.compare(r), ch = P.checks(r);
    return (cmp.length ? '<table class="q tm-chk"><tr class="gh"><th>Quantity</th><th style="text-align:right">CFD</th><th style="text-align:right">' + P.against(r) + '</th></tr>' + cmp.map(c => row([H(c[0]), '<b>' + val(c[1], c[3]) + '</b>', val(c[2], c[3])])).join('') + '</table>' : '')
      + (ch.length ? '<table class="q tm-chk"><tr class="gh"><th>Check</th><th style="text-align:right">Value</th><th style="text-align:right">Limit</th><th>State</th></tr>' + ch.map(c => row([H(c.label), '<b>' + H(c.value) + '</b>', H(c.limit), glyph(c.st) + '<span>' + c.word + '</span>'])).join('') + '</table>' : '') + (r.not_checked ? '<div class="banner">' + GL.warn + '<span>NOT CHECKED: ' + H(r.not_checked) + '.</span></div>' : P.whys(r).map(w => '<div class="hint">NOT CHECKED: ' + H(w) + '.</div>').join('')) + (r.unchecked || r.flags || []).map(w => '<div class="hint">' + H(w) + '</div>').join('');
  };
  const key = ser => '<div class="key2">' + ser.map(s => '<span><i style="background:var(' + s.c + ');border-color:var(' + s.c + ')"></i>' + H(s.n) + '</span>').join('') + '</div>';
  const drawHist = () => {
    const a = q('#rnRes'), b = q('#rnMon'); if (!a || !b) return; const h = S.hist, R = h && h.residuals, M = h && h.monitor, KC = ['--s1', '--s2', '--s3', '--s4', '--s5', '--s7'], X = P.axis(S.job), xs = it => it.map(v => v * X.k);
    if (!R || !(R.iteration || []).length) a.innerHTML = '<div class="empty">No iterations yet.</div>'; else {
      const ser = Object.keys(R.fields).map((k, i) => ({ n: k, c: KC[i % KC.length], x: xs(R.iteration), y: P.logs(R.fields[k]) })), all = [].concat(...ser.map(s => s.y)).filter(isFinite), lo = Math.floor(Math.min(...all)), hi = Math.ceil(Math.max(...all));
      const yt = []; for (let v = lo; v <= hi; v++) yt.push(v); C.chart(a, { h: 170, series: ser, ylo: lo, yhi: hi, yticks: yt.length > 8 ? yt.filter((v, i) => !(i % 2)) : yt, yfmt: v => '1e' + v, xlab: X.lab, right: 28, tipTitle: X.tip });
      a.insertAdjacentHTML('beforeend', key(ser));
    }
    if (!M || !(M.iteration || []).length) b.innerHTML = '<div class="empty">Nothing to watch yet.</div>'; else {
      const gs = P.groups(M.series); b.innerHTML = gs.map((g, i) => '<div class="sub2">' + H(P.words(g.quantity)) + '</div><div id="rnMon' + i + '"></div>').join('');
      gs.forEach((g, i) => { const n = g.series.length, many = n > 6; C.chart(q('#rnMon' + i), { h: gs.length > 1 ? 120 : 170, unit: g.unit || undefined, series: g.series.map((s, k) => ({ n: P.words(s.name), c: KC[k % KC.length], x: xs(M.iteration), y: s.values, w: many ? 1.2 : 2 })), dec: 3, xlab: i === gs.length - 1 ? X.lab : null, right: 28, tipTitle: X.tip }); if (n > 1) q('#rnMon' + i).insertAdjacentHTML('beforeend', many ? '<div class="hint">' + n + ' curves, ' + H(g.series[0].name) + ' to ' + H(g.series[n - 1].name) + '.</div>' : key(g.series.map((s, k) => ({ n: P.words(s.name), c: KC[k % KC.length] })))); });
    }
  };

  /* ---- the list: CFD runs and the finite-element checks of the open design ---- */
  const listHTML = () => {
    const cfd = (S.list || []).map(j => { const st = P.listed(j); return '<tr class="pick' + (j.id === S.sel ? ' sel' : '') + '" data-rnj="' + H(j.id) + '" tabindex="0"><td class="sy">' + H(title(j.name)) + '</td><td>CFD' + (j.where === 'github' ? ', GitHub' : '') + '</td><td class="tm-st">' + glyph(st[0]) + '<span>' + st[1] + '</span></td><td>' + H(P.live(j.state) ? Math.round(P.frac(j) * 100) + ' %' + (j.seconds_left > 0 ? ', ' + P.time(j.seconds_left) + ' left' : '') : '') + '</td><td>' + H(when(j.created)) + '</td></tr>'; });
    const fe = FE.filter(() => engine.cfg && (engine.cfg.cooling || []).length && engine.cfg.structures).map(f => { const t = Object.values(A.tk).find(x => x && x.name === f[0]), busy = t && t.busy, old = t && !busy && !String(t.key).startsWith(engine.key()), pr = engine.s.tprog[f[0]]; return '<tr><td class="sy">' + C.wk('three-fires', H(f[1])) + '</td><td>FEA</td><td class="tm-st">' + (busy ? GL.running + '<span>Running</span>' : old ? GL.stale + '<span>Stale, the design has changed</span>' : t && t.err ? GL.fail + '<span>Failed</span>' : t && t.d ? GL.pass + '<span>Finished</span>' : GL.idle + '<span>Not run</span>') + '</td><td>' + (busy ? Math.round(((pr && pr.frac) || 0) * 100) + ' %' : f[2]) + '</td><td><button class="bt sm" data-rnfe="' + f[3] + ':' + f[4] + '">Open</button></td></tr>'; });
    return '<div class="tm-scroll"><table class="q tm-chk"><tr class="gh"><th>Run</th><th>Kind</th><th>State</th><th>Progress</th><th>Started</th></tr>' + (cfd.join('') || '<tr><td colspan="5" class="hint">No CFD run yet.</td></tr>') + fe.join('') + '</table></div>';
  };

  /* ---- a new run ---- */
  const src = () => { const f = S.form; if (!f.src) return null; if (f.src.startsWith('case:')) return { case: f.src.slice(5) }; const o = { config: engine.noFault(engine.cfg), kind: f.src.slice(7) }, c = num(f.cells), i = num(f.iters); if (isNum(c)) o.cells_across = c; if (isNum(i) && P.asks(S.over.engine_kinds, o.kind, S.over.defaults).iterations) o.iterations = i; return o; };
  const RANGE = { nprocs: [1, () => (S.over ? S.over.machine.cores : 1), 'Processes', 1], hours: [0.01, () => 240, 'Time limit'], cells: [8, () => 64, 'Cells across', 1], iters: [10, () => 50000, 'Iterations', 1] };
  const formError = () => { for (const k in RANGE) { const t = String(S.form[k]).trim(), R = RANGE[k], v = num(t); if (t === '') continue; if (!isNum(v) || v < R[0] || v > R[1]() || (R[3] && v !== Math.round(v))) return R[2] + ': ' + (R[3] ? 'a whole number' : 'a number') + ' from ' + R[0] + ' to ' + R[1]() + '.'; } return ''; };
  const formHTML = () => {
    const o = S.over, f = S.form; if (!o) return '<div class="empty">Reading what this computer can run</div>'; const own = f.src.startsWith('engine:'), ask = P.asks(o.engine_kinds, f.src.slice(7), o.defaults), of = o.openfoam, inp = (k, ph, u) => '<input data-rnf="' + k + '" inputmode="decimal" autocomplete="off" aria-label="' + RANGE[k][2] + '" value="' + H(f[k]) + '" placeholder="' + ph + '"><u>' + (u || '') + '</u>';
    const opt = (v, t) => '<option value="' + H(v) + '"' + (f.src === v ? ' selected' : '') + '>' + H(t) + '</option>', R = (l, c) => '<tr><td class="sy">' + l + '</td><td class="v">' + c + '</td></tr>', p = S.pred, tight = p && p.estimate.memory_gb > o.machine.available_gb - o.reserve_gb;
    return (of.found ? '' : '<div class="banner">' + GL.warn + '<span>' + H(of.message) + '</span></div>')
      + '<div class="two"><table class="q rn-f"><tr class="gh"><th colspan="2">Case</th></tr>' + R(C.wk('cfd-runs', 'Case'), '<select data-rnf="src"><option value="">Choose a case</option><optgroup label="This engine">' + o.engine_kinds.map(k => opt('engine:' + k.kind, k.title)).join('') + '</optgroup><optgroup label="Named cases">' + (S.cases || []).map(c => opt('case:' + c.name, c.title)).join('') + '</optgroup></select>')
      + (own ? R(ask.cells, inp('cells', ask.n)) + (ask.iterations ? R('Iterations', inp('iters', ask.iterations)) : '') : '') + '</table>'
      + '<table class="q rn-f"><tr class="gh"><th colspan="2">Computer</th></tr>' + R('Run on', '<select data-rnf="where"><option value="local"' + (f.where === 'local' ? ' selected' : '') + '>This computer</option>' + (o.github.found && !own ? '<option value="github"' + (f.where === 'github' ? ' selected' : '') + '>GitHub, public</option>' : '') + '</select>') + (f.where === 'local' ? R('Processes', inp('nprocs', 'all that fit', 'of ' + o.machine.cores)) + R('Time limit', inp('hours', 'none', 'h')) : '') + '</table></div>'
      + (p ? '<div class="hint' + (tight ? ' rn-tight' : '') + '">' + H(fmt(p.cells) + ' cells, ' + fmt(p.iterations) + ' iterations, about ' + fmt(p.estimate.memory_gb, 1) + ' GB and ' + P.time(p.estimate.seconds) + ' on ' + p.estimate.nprocs + ' processes.' + (tight ? ' This computer has ' + fmt(o.machine.available_gb, 1) + ' GB free, of which ' + fmt(o.reserve_gb, 1) + ' GB are kept for the rest.' : '')) + '</div>' : '')
      + '<div class="act"><button class="bt" data-rn="predict"' + (f.src && !S.busy ? '' : ' disabled') + '>Estimate size and time</button><button class="bt def" data-rn="new"' + (f.src && !S.busy && (of.found || f.where === 'github') ? '' : ' disabled') + '>Start</button>' + (S.busy ? '<span class="hint">' + GL.running + ' ' + H(S.busy) + '</span>' : '') + '</div>' + (S.err ? '<div class="banner bad">' + GL.fail + '<span>' + H(S.err) + '</span></div>' : '') + (S.msg ? '<div class="hint">' + H(S.msg) + '</div>' : '');
  };

  /* ---- drawing: each part on its own, so that a field that is being typed in stays ---- */
  const put = (id, html) => { const e = q('#' + id); if (!e || e._h === html || (e.contains(document.activeElement) && /^(INPUT|SELECT)$/.test(document.activeElement.tagName))) return; e._h = html; C.keepFocus(e, () => { e.innerHTML = html; }); };
  const draw = () => {
    if (!on()) return; const nat = q('#nat'); if (!nat) return; if (!q('#rnHead')) {
      const card = (id, wk, t, sub, body) => '<div class="xyt" id="' + id + '">' + cap(wk, t, sub) + '<div class="cbd">' + body + '</div></div>';
      nat.innerHTML = '<div class="natpage rn" style="--mod:var(--a-neutral)">' + card('rn-run', 'cfd-runs', 'Run', '', '<div id="rnHead"></div><div class="two rn-two"><div id="rnPic"></div><div id="rnTab"></div></div>')
        + card('rn-hist', 'cfd-runs', 'Convergence', 'residuals, and what the case watches', '<div class="two"><div id="rnRes"></div><div id="rnMon"></div></div>') + card('rn-list', 'cfd-runs', 'Runs', 'CFD runs go on when the app is closed', '<div id="rnList"></div>') + card('rn-new', 'cfd-runs', 'New CFD run', 'one at a time on this computer', '<div id="rnForm"></div>')
        + '<div class="xyt" id="rn-log">' + cap('cfd-runs', 'Solver log', '') + '<div class="cbd"><details id="rnLogD"><summary>Last lines</summary><pre id="rnLog"></pre></details></div></div></div>';
      q('#rnLogD').addEventListener('toggle', () => { if (q('#rnLogD').open) readLog(); });
    }
    put('rnHead', headHTML()); put('rnPic', picHTML()); drawPic(); put('rnTab', tabHTML()); put('rnList', listHTML()); put('rnForm', formHTML()); const key = JSON.stringify([S.sel, S.hist && S.hist.residuals.iteration.length, S.hist && S.hist.residuals.iteration.slice(-1), q('#rnRes').clientWidth]); if (key !== S.histKey) { S.histKey = key; drawHist(); }
  };
  const readLog = async () => { const e = q('#rnLog'); if (!e || !S.sel) return; try { const d = await get('/jobs/' + encodeURIComponent(S.sel) + '/log'); e.textContent = d.text || 'Empty.'; e.scrollTop = e.scrollHeight; } catch (x) { e.textContent = x.message; } };

  /* ---- reading: the run every 2 s while it works, its histories and results less often, the list in between ---- */
  const readJob = async full => {
    const id = S.sel; if (!id) return; let j; try { j = await get('/jobs/' + encodeURIComponent(id)); } catch (e) { if (id === S.sel) { S.sel = null; S.job = null; ls.set('Run', ''); } return; } if (id !== S.sel) return;
    const was = S.job, ended = was && was.id === id && P.live(was.state) && !P.live(j.state); S.job = j; S.tick = (S.tick || 0) + 1; if (full || ended || (P.live(j.state) && S.tick % 3 === 0)) {
      const [h, r] = await Promise.all([get('/jobs/' + encodeURIComponent(id) + '/history?points=400').catch(() => null), get('/jobs/' + encodeURIComponent(id) + '/results').catch(e => ({ _err: e.message }))]); if (id !== S.sel) return;
      S.hist = h; S.res = r && !r._err ? r : null; S.resErr = r && r._err ? P.missing(r._err) : ''; S.picAt = (h && h.residuals.iteration.slice(-1)[0]) || 0;
    }
  };
  const readList = async () => {
    const d = await get('/jobs'), before = S.list; S.list = d.jobs; if (before) S.list.forEach(j => { const b = before.find(x => x.id === j.id); if (b && P.live(b.state) && !P.live(j.state)) C.log('The solver run "' + title(j.name) + '" ' + { finished: 'has finished', stopped: 'was stopped', failed: 'failed' }[j.state] + '.', j.state === 'finished' ? 'k' : 'w'); });
    if (!S.sel && S.list.length) pick(S.list[0].id);
  };
  let timer = 0, round = 0; const beat = async () => {
    clearTimeout(timer); const busy = (S.list || []).some(j => P.live(j.state)); round++;
    try { if (on()) { if (S.job && P.live(S.job.state)) await readJob(false); if (busy ? round % 3 === 0 : round % 5 === 0) await readList(); draw(); } else if (busy && round % 5 === 0) await readList(); } catch (e) { /* the server is away: the status in the title bar says so */ }
    if (on() || (S.list || []).some(j => P.live(j.state))) timer = setTimeout(beat, 2000); else timer = 0;
  };
  const pick = async id => { S.sel = id; ls.set('Run', id); S.job = S.hist = S.res = null; S.resErr = ''; S.planeName = null; draw(); await readJob(true); draw(); if (q('#rnLogD') && q('#rnLogD').open) readLog(); };
  const open_ = async () => {
    draw(); try { S.over = await get(''); draw(); await readList(); draw(); if (S.sel && !S.job) await pick(S.sel); if (!S.cases) { S.cases = (await get('/cases')).cases; draw(); } } catch (e) { S.err = e.message; draw(); } if (!timer) beat();
  };
  const act = async (what, busy, f) => { S.err = S.msg = ''; S.busy = busy; draw(); try { await f(); } catch (e) { S.err = e.message; } S.busy = ''; const a = document.activeElement; if (a && a.closest && a.closest('#rnForm')) a.blur(); draw(); if (!timer) beat(); };
  const opts = () => { const f = S.form, o = { where: f.where }, n = num(f.nprocs), h = num(f.hours); if (f.where === 'local') { if (isNum(n)) o.nprocs = n; if (isNum(h)) o.time_limit_h = h; } return o; };
  document.addEventListener('click', e => {
    if (!on()) return; const b = e.target.closest('[data-rn]'), r = e.target.closest('[data-rnj]'), f = e.target.closest('[data-rnfe]'), p = e.target.closest('[data-rnplane] button');
    if (f) { const [st, sec] = f.dataset.rnfe.split(':'); C.gotoStage(st, sec); return; } if (r) { pick(r.dataset.rnj); return; } if (p) { S.planeName = p.dataset.v; draw(); return; } if (!b || b.disabled) return; const k = b.dataset.rn, bad = k === 'predict' || k === 'new' ? formError() : ''; if (bad) { S.err = bad; S.msg = ''; draw(); return; }
    if (k === 'predict') act(k, 'Working out the size', async () => { S.pred = await post('/predict', src()); });
    if (k === 'new') act(k, 'Writing the case and starting it', async () => { const j = await post('/jobs', Object.assign(src(), opts())); if (!j.started) S.err = 'The case is written and has not started. ' + (j.not_started || ''); else C.log('The solver run "' + title(j.name) + '" has started.', 'k'); await readList(); await pick(j.id); });
    if (k === 'stop') act(k, '', async () => { await post('/jobs/' + encodeURIComponent(S.sel) + '/stop'); S.msg = 'The solver writes its fields and ends at the next iteration.'; await readJob(false); });
    if (k === 'start') act(k, '', async () => { await post('/jobs/' + encodeURIComponent(S.sel) + '/start', { where: S.job.where || 'local' }); await readList(); await readJob(false); });
  });
  document.addEventListener('keydown', e => { if (on() && (e.key === 'Enter' || e.key === ' ') && e.target.dataset && e.target.dataset.rnj) { e.preventDefault(); pick(e.target.dataset.rnj); } });
  document.addEventListener('input', e => { const k = e.target.dataset && e.target.dataset.rnf; if (!k || e.target.tagName !== 'INPUT') return; S.form[k] = e.target.value; const m = formError(); e.target.classList.toggle('bad', !!m && m.startsWith(RANGE[k][2])); if (k === 'cells' || k === 'iters') S.pred = null; });
  document.addEventListener('change', e => { const k = e.target.dataset && e.target.dataset.rnf; if (!k || e.target.tagName !== 'SELECT') return; S.form[k] = e.target.value; if (k === 'src') { S.pred = null; if (S.form.src.startsWith('engine:')) S.form.where = 'local'; } S.err = S.msg = ''; e.target.blur(); draw(); });
  C.natPages[PAGE] = { title: 'Results: Solver runs', stage: 'nozzle', mount: () => { S.histKey = null; open_(); }, after: () => draw() };
  const at = C.STATE.RESULTS.findIndex(x => x.id === 'R.2c'); C.STATE.RESULTS.splice(at + 1, 0, { id: 'R.2d', label: 'Solver runs', emb: PAGE });
  window.addEventListener('resize', () => { if (on()) { S.histKey = null; setTimeout(draw, 160); } });
  C.solverRuns = { S, pick, draw };
})(typeof window !== 'undefined' ? window : globalThis);
