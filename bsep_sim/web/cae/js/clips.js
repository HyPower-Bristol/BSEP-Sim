// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: the videos that stand in the pages (player: clip.js). Nozzle start-up and settled flow (2.5), fuel manifold (9.10): stored OpenFOAM runs, or the newest
   start-up run of the user. Coolant along the channels (4.4): the cooling run of the open design. */
(function (C) {
  const { q, A } = C, V = C.cfdVideo, TAU = 2 * Math.PI, css = t => t.filter((_, i) => i % 15 === 0).map(c => 'rgb(' + c + ')'), T1 = () => engine.s.t1;
  const wide = C.H('Results, CFD videos'), more = '<a class="wk" role="link" tabindex="0" data-clip="all">' + wide + '</a> has the other views and saves them.';
  /* the engine of the stored runs (data/verification/plume_startup): what tells whether it is the open one. Held to the data by tests/test_cae_clip.py */
  const DEMO = { pc: 40e5, of: 1.2, d_exit: 0.0617536, x_exit: 0.0590898, channels: 24 };
  const differs = (r, what) => {
    const g = T1() && T1().geometry, c = engine.cfg; if (!g || !c) return ''; const off = (a, b) => Math.abs(a / b - 1) > 0.005, L = [];
    const o = c.operating; if (off(o.pc, r.pc)) L.push('chamber pressure');
    /* the demo runs are of LOx and IPA at one O/F. A run of the user holds the gas temperature of its mixture, T0 = Tc eta_c*^2 (cfd/gas_wall.py) */
    if (r.of ? off(o.of, r.of) || (o.fuel || 'IPA') !== 'IPA' || (o.oxidizer || 'LOX') !== 'LOX' : r.T0 && Math.abs(r.T0 / (T1().perf.tc * o.eta_cstar ** 2) - 1) > 0.01) L.push('mixture');
    if (r.wall && r.wall.x.some((x, i) => x * 1e3 >= g.contour_x_mm[0] && x * 1e3 <= g.contour_x_mm[g.contour_x_mm.length - 1] && off(C.interp(g.contour_x_mm, g.contour_r_mm, x * 1e3), r.wall.r[i] * 1e3))) L.push('nozzle wall'); if (off(g.d_e, r.d_exit)) L.push('exit diameter'); if (off(g.x_exit, r.x_exit)) L.push('nozzle length'); if (r.channels && ((c.cooling || [])[0] || {}).n_channels !== r.channels) L.push('number of channels');
    return L.length ? 'Not the open design. This run is of ' + what + '. Different here: ' + L.join(', ') + '.' : '';
  };
  /* ---- nozzle ---- */
  const N = { view: 'time', src: null, gen: 0 };
  const newest = async () => { try { const j = (await api('GET', '/api/cfd/jobs')).jobs.filter(x => x.name === 'nozzle_startup' && x.state === 'finished').sort((a, b) => b.created - a.created)[0]; return j ? j.id : 'demo'; } catch (e) { return N.src || 'demo'; } };
  /* each time the page is drawn: a run that has finished since a video was loaded takes its place */
  const renew = async host => { const src = await newest(); if (!N.src || src === N.src || !host.isConnected) return; N.src = src; N.gen++; host.lastChild.innerHTML = ''; nozzle(host); };
  const nozzle = host => {
    if (!host) return; const time = N.view === 'time'; if (!host.firstChild) host.innerHTML = '<div class="seg" id="clipNz"></div><div></div>';
    host.firstChild.innerHTML = [['time', 'Start-up'], ['stream', 'Settled flow']].map(([k, t]) => '<button data-clipnz="' + k + '" class="' + (k === N.view ? 'on' : '') + '">' + t + '</button>').join('');
    if (N.src) renew(host);
    C.clip(host.lastChild, { id: 'nz-' + N.view, key: 'run' + N.gen, title: time ? 'The nozzle starting up, Mach number' : 'Gas running through the nozzle, Mach number', status: 'UNVALIDATED', aspect: 3.05, poster: '/cae/img/clip-' + N.view + '.webp',
      frames: m => (time && m ? V.length(m) : 240), fps: 30, load: async () => V.movie(N.src = await newest()), aria: 'Mach number in the nozzle and the plume',
      paint: (cv, m, i) => (time ? V.startup(cv, m, 'mach', i) : V.flow(cv, m, 'mach', i / 240)), says: time ? (m, i) => 't = ' + V.time(m, i).toFixed(2) + ' ms' + (V.time(m, i) > 1.05 ? ', sped up' : '') : null,
      scale: m => ({ name: m.quantities.mach.label, unit: '', lo: m.quantities.mach.lo, hi: m.quantities.mach.hi, colours: css(V.table('mach')) }),
      stale: m => (m && N.src !== 'demo' ? differs({ pc: m.gas.p0, T0: m.gas.T0, d_exit: m.d_exit, x_exit: m.x_exit, wall: m.wall }, 'an earlier design') : differs(Object.assign({}, DEMO, { channels: 0, wall: m && m.wall }), 'the demo engine at a mixture ratio of 1.2')),
      note: (time ? 'Time-resolved OpenFOAM run from still air. The chamber pressure rises on a straight line over 0.8 ms, which is chosen and not a valve. After 1.05 ms the video speeds up.' : 'One settled solution of OpenFOAM. The marks run with the gas, but the flow does not change with time.') + ' One gas, frictionless walls.', more });
  };
  /* ---- fuel manifold ---- */
  const ring = (host, builtIn) => {
    if (!host) return; host.hidden = !builtIn; if (!builtIn) return;
    C.clip(host, { id: 'ring', title: 'Fuel through the built-in manifold', status: 'UNVALIDATED', aspect: 16 / 9, poster: '/cae/img/clip-ring.webp', frames: 360, fps: 30, load: () => V.ring(), aria: 'Streamlines in the fuel manifold, coloured by speed',
      paint: (cv, m, i) => V.turning(cv, m, i / 360), scale: m => ({ name: 'Speed', unit: 'm/s', lo: 0, hi: m.v_top, colours: css(V.table('lines')) }),
      stale: () => { const c = engine.cfg.collector || {}, m = engine.cfg.manifold_shape || {}; return differs(DEMO, 'the demo engine at a mixture ratio of 1.2') || ((m.ring === 'outlet' && m.side_port) || ['side', 'side_end', 'blend', 'passages', 'bore', 'angle'].some(k => c[k]) ? 'Not the open design. This run is of the manifold with its automatic sizes.' : ''); },
      note: 'OpenFOAM run of the demo engine, averaged over time. The marks run with the fuel, from the 24 jacket channels into the ring and out through 4 passages. The flow does not change with time.', more });
  };
  /* ---- coolant along the channels, from the cooling run ---- */
  const LOOP = 6, FPS = 30, MARKS = 6;
  /* one line [x, y, z (mm), colour 0 to 1, time s] per channel, in the way the coolant runs. Two where the channels divide */
  const paths = (g, legs) => {
    const n = g.x_mm.length, out = [], T = legs.flatMap(l => l.T_b), lo = Math.min(...T), hi = Math.max(...T), ip = C.interp, rows = [];
    const sides = g.branches.some(b => b > 1) ? [0, 0.5] : [0];
    for (let c = 0; c < g.n_channels; c++) for (const s of sides) {
      const l = legs[c % legs.length], up = l.T_b[l.T_b.length - 1] > l.T_b[0], x0 = l.x[0], x1 = l.x[l.x.length - 1]; let run = [];
      const end = () => { if (run.length > 1) rows.push(run); run = []; };
      for (let k = 0; k < n; k++) {
        const i = up ? k : n - 1 - k, x = g.x_mm[i]; if (x < x0 - 1e-6 || x > x1 + 1e-6 || !(g.h_mm[i] > 0) || (s && g.branches[i] < 2)) { end(); continue; }
        const r = g.r_mm[i] + g.t_mm[i] + 0.5 * g.h_mm[i], a = g.phase_rad[i] + TAU * (c + s) / g.n_channels, u = Math.max(0.1, ip(l.x, l.u, x)), p = [x, r * Math.cos(a), r * Math.sin(a), (ip(l.x, l.T_b, x) - lo) / ((hi - lo) || 1), 0];
        run.push([p, u, c, up]);
      }
      end();
    }
    /* time from the inlet: the lines of the divided part start where the first line of the same channel is then */
    const clock = {}; for (const row of rows) { const c = row[0][2]; let t = 0, base = clock[c]; if (base) { const near = base.reduce((b, p) => (Math.abs(p[0] - row[0][0][0]) < Math.abs(b[0] - row[0][0][0]) ? p : b)); t = near[4]; } const line = row.map(([p, u], i) => { if (i) { const o = row[i - 1][0]; t += Math.hypot(p[0] - o[0], p[1] - o[1], p[2] - o[2]) / 1000 / u; } p[4] = t; return p; }); if (!base) clock[c] = line; out.push(line); }
    return { lines: out, lo, hi, time: Math.max(...out.map(l => l[l.length - 1][4])) };
  };
  const coolant = host => {
    if (!host) return; const t = C.task('g3d', 'geom3d', { nx: 220 }, { run: true, label: '3-D geometry', stage: A.stage }), g = t && (t.d || t.prev), t2 = engine.s.t2, ci = t2 && t2.circuits && t2.circuits[0]; host.hidden = !(g && g.n_channels && ci); if (host.hidden) return;
    const old = !engine.ready2() || !t.d || t.old, legs = ci.legs.map(l => { const ix = l.x_mm.map((_, i) => i).sort((a, b) => l.x_mm[a] - l.x_mm[b]), f = k => ix.map(i => l[k][i]); return { x: f('x_mm'), u: f('velocity'), T_b: f('T_b') }; });
    const key = [g.n_channels, g.phase_rad[g.phase_rad.length - 1], g.h_mm.reduce((a, v) => a + v, 0), legs.map(l => l.T_b.concat(l.u).reduce((a, v, i) => a + v * (1 + i % 7), 0))].join();
    C.clip(host, { id: 'coolant', key, title: 'Coolant along the channels', status: 'From the one-dimensional cooling run', aspect: 2.3, ready: true, frames: LOOP * FPS, fps: FPS, aria: 'Coolant running through the channels round the engine, coloured by its temperature',
      load: () => { const p = paths(g, legs); return Object.assign(p, { g, paths: p.lines }); }, paint: (cv, d, i) => V.jacket(cv, d, i / (LOOP * FPS), MARKS),
      says: d => 'slowed ' + Math.round(LOOP / d.time).toLocaleString('en-GB') + ' times', scale: d => { const c = KIND.T.to; return { name: 'Coolant temperature', unit: ku('T'), lo: c(d.lo), hi: c(d.hi), colours: css(V.table('warm')) }; },
      stale: () => (old ? 'The design has changed since this cooling run. The video is of the design before.' : ''),
      note: 'The marks run at the coolant speed of each place, slowed down. The outer wall is left off. One speed and one temperature for a section of the channel, so this is not a flow field.' + (t2.circuits.length > 1 ? ' The first of ' + t2.circuits.length + ' circuits.' : '') });
  };
  document.addEventListener('click', e => { const t = e.target, n = t.closest && t.closest('[data-clipnz]'); if (n) { N.view = n.dataset.clipnz; const h = n.parentElement.parentElement; h.innerHTML = ''; nozzle(h); } if (t.closest && t.closest('[data-clip=all]')) C.openEmbed('r:video'); });
  C.clips = { nozzle, ring, coolant, paths, DEMO };
})(window.CAE);
