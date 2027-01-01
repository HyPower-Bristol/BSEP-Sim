// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* The build-up animation of the 3-D view: the engine of the open design is put together piece by piece under a moving camera, then the coolant
   runs through its channels as glowing streaks. view3d.js calls apply() from drawList(), extra() from draw() and tick() from frame(); looks.js
   records it. Nothing here computes a result: the streaks take their speed and colour from the cooling results (view3d.js stepParticles) and are
   left out when there are none. */
(function (C) {
  const { A, q } = C, V = C.view3d, L = V.looks, B = V.build = {};
  const TOTAL = 30, FPS = 30, TAU = Math.PI * 2, D2R = Math.PI / 180;
  /* key, seconds (scaled to TOTAL over the steps this design has), label, the draws that appear in the step, and the camera:
     [bearing deg, elevation deg, distance as a part of the whole-engine distance, point looked at along the engine (0 injector, 1 exit, 't' throat)] */
  const STEPS = [
    ['gas', 3, 'Gas contour', /^gas$/, [[0, 0, 0.95, 0.5], [0, 4, 0.9, 0.5], [32, 20, 0.85, 0.5]]],
    ['liner', 2.5, 'Inner wall', /^hot$/, [[38, 22, 0.82, 0.45], [52, 24, 0.75, 0.55]]],
    ['chan', 3.5, 'Cooling channels', /^chw$/, [[-10, 14, 0.82, 0.5], [18, 20, 0.76, 0.5], [40, 26, 0.82, 0.5]]],
    ['rib', 2, 'Ribs between the channels', /^rib$/, [[40, 26, 0.8, 0.5], [20, 30, 0.78, 0.5]]],
    ['outer', 2.5, 'Outer wall and channel manifolds', /^(cli|clo|man_[ab])$/, [[30, 22, 0.85, 0.5], [8, 14, 0.8, 0.5]]],
    ['inj', 2, 'Injector plate', /^inj$/, [[-62, 22, 0.55, 0.05], [-50, 16, 0.45, 0.05]]],
    ['flow', 7, 'Coolant flow', null, [[24, 14, 0.78, 0.5], [6, 12, 0.76, 0.5], [-20, 18, 0.8, 0.5], [-34, 24, 0.85, 0.5]]],
    ['ports', 2.5, 'Ports and fuel outlet', /^fit-(inlet|outlet|line|manifold)$/, [[-36, 26, 1.0, 0.35], [-16, 20, 0.88, 0.35]]],
    ['eng', 2, 'Engraving', /^fit-eng-/, [[-6, 10, 0.42, 0.4], [14, 12, 0.36, 0.45]]],
    ['body', 2.5, 'Flange, ribs and mounts', /^fit-/, [[30, 30, 0.95, 0.45], [52, 24, 0.82, 0.45]]],
    ['done', 6.5, 'Finished engine', null, [[-52, 20, 0.62, 0.2], [-50, 18, 0.58, 0.12], [-18, 12, 0.62, 0.4], [20, 16, 0.55, 0.6], [38, 22, 0.95, 0.5]]]
  ];
  /* the same steps with the solid engine of the Full render look (cad/solid.py): every piece is the finished engine's own, so nothing is swapped at the end */
  const cam = key => STEPS.find(s => s[0] === key)[4], P_ = '^fit-hero-';
  const SOLID = [
    ['gas', 3, 'Gas contour', /^gas$/, cam('gas')],
    ['liner', 2.5, 'Inner wall', RegExp(P_ + 'build-inner$'), cam('liner')],
    ['chan', 3.5, 'Cooling channels', /^chw$/, cam('chan')],
    ['rib', 2, 'Ribs between the channels', RegExp(P_ + 'channel-ribs$'), cam('rib')],
    ['outer', 2.5, 'Outer wall and channel manifolds', RegExp(P_ + 'build-outer$'), cam('outer')],
    ['flow', 6, 'Coolant flow', null, cam('flow')],
    ['flange', 2, 'Flange', RegExp(P_ + '(body|build)-flange'), [[-62, 22, 0.8, 0.2], [-50, 18, 0.62, 0.12]]],
    ['body', 3, 'Mounts and ribs', RegExp(P_ + '(body-(lugs|fins)|ring-ribs|isogrid|mount)'), [[-20, 24, 0.95, 0.45], [28, 26, 0.8, 0.5]]],
    ['ports', 2.5, 'Ports and fittings', RegExp(P_ + '(body-ports|thread-|fit-)'), [[28, 26, 0.9, 0.5], [-8, 30, 0.72, 0.4]]],
    ['eng', 2, 'Engraving', RegExp('^fit-eng-|' + P_ + 'mark'), cam('eng')],
    ['done', 6.5, 'Finished engine', RegExp(P_ + 'body-wall'), cam('done')]
  ];
  const HIDDEN = RegExp('^(gas|chw)$|' + P_ + 'build-');      // inside the finished engine, or the same surface as its wall
  const solid = S => { const M = S.hero() && C.HERO.meshes(() => S.invalidate()); return M && M.meshes.some(m => /^build-/.test(m.name)) ? M : null; };
  /* pieces that arrive as one: the flange with its machined faces, a port with its thread, a fitting with its nut */
  const group = name => name.replace(P_.slice(1), '').replace(/-faced$/, '').replace(/^build-(?=flange)/, 'body-').replace(/^(body-ports|thread)-/, 'port-').replace(/^(fit-[a-z]+)-.*/, '$1');
  const table = S => (S.bu && S.bu.solid ? SOLID : STEPS);
  const stepOf = (S, name) => { const s = table(S).find(s_ => s_[3] && s_[3].test(name)); return s ? s[0] : null; };
  const smooth = v => { v = Math.max(0, Math.min(1, v)); return v * v * (3 - 2 * v); };
  const results = S => S.model && S.model.L && S.g && S.g.nb ? S.model.L : null;

  /* every solid of the design, with the cuts and the part switches of the options panel ignored (they are put back by stop()) */
  const solids = S => { const M = solid(S); S.bu.solid = !!M; return M ? S.partDraws().filter(d => /^(gas|chw)$/.test(d.name)).concat(S.fitDraws(M, true)) : S.partDraws().concat(S.fitDraws()); };
  const plan = S => {
    const have = new Set(solids(S).map(d => stepOf(S, d.name)));
    const steps = table(S).filter(s => (s[0] === 'flow' ? results(S) : s[0] === 'done' || have.has(s[0])));
    const k = TOTAL / steps.reduce((a, s) => a + s[1], 0); let t = 0;
    S.bu.steps = steps.map(s => ({ key: s[0], label: s[2], cam: s[4], t0: t, t1: (t += s[1] * k) }));
  };
  const at = bu => { const i = bu.steps.findIndex(s => bu.t < s.t1); return i < 0 ? bu.steps.length - 1 : i; };

  /* ---- the camera: a path through the keys of each step, eased over the joins ---- */
  const shot = (S, s, p) => {
    const K = s.cam, u = smooth(p) * (K.length - 1), i = Math.min(K.length - 2, Math.floor(u)), f = u - i, g = S.g;
    const x = k => (k[3] === 't' ? g.xt : g.x0 + (g.x1 - g.x0) * k[3]), mix = (a, b) => a + (b - a) * f;
    return [mix(K[i][0], K[i + 1][0]), mix(K[i][1], K[i + 1][1]), mix(K[i][2], K[i + 1][2]), mix(x(K[i]), x(K[i + 1]))];
  };
  const camera = S => {
    const bu = S.bu, i = at(bu), now = bu.steps[i], c = S.cam, size = S.size().join('x');
    if (bu.size !== size) { c.yaw = 30 * D2R; c.pitch = 22 * D2R; S.fit(); bu.size = size; bu.d0 = c.dist; }      // the distance that holds the whole engine
    let v = shot(S, now, (bu.t - now.t0) / (now.t1 - now.t0));
    if (i) { const from = shot(S, bu.steps[i - 1], 1), w = smooth((bu.t - now.t0) / 0.9); v = v.map((a, k) => from[k] + (a - from[k]) * w); }
    c.yaw = v[0] * D2R; c.pitch = v[1] * D2R; c.dist = bu.d0 * v[2]; c.target = [v[3], S.shot ? 0 : -0.14 * c.dist * Math.tan(c.fov / 2), 0];      // on screen, clear of the bar
  };
  const setTime = (S, t) => {
    const bu = S.bu; bu.t = Math.max(0, Math.min(TOTAL, t)); const now = bu.steps[at(bu)], flow = now.key === 'flow';
    bu.dark = L.dark = flow;      // the streaks are read against a dark room in every look
    if (flow !== S.st.flow) { S.st.flow = flow; S.particles = null; }
    if (flow && !S.particles) S.stepParticles(0);
    camera(S);
  };

  /* ---- how each piece arrives ---- */
  const arrive = (S, d, key, p, j, n, list) => {      // piece j of n in this step
    const g = S.g, len = g.x1 - g.x0, e = smooth(p * 1.3);
    if (key === 'gas') d.arc = Math.max(1e-4, smooth((p - 0.35) * 1.8));      // revolved from the contour drawn first
    else if (key === 'rib' || key === 'outer' || key === 'eng' || /-(ring-ribs|isogrid)/.test(d.name)) d.arc = Math.max(1e-4, smooth(p * 1.2));      // wrapped round the axis
    else if (key === 'liner') d.clip = g.x0 - 1 + (len + 2) * e;
    else if (key === 'chan' && p < 0.82) {      // one channel after the other round the engine, each running along its own helix
      for (let b = 0; b < g.nb; b++) {
        const P = S.part['chh' + b], u = smooth((p * 1.25 - 0.5 * b / g.nb) / 0.5); if (!P || !u) continue;
        list.push(Object.assign({}, d, { name: 'chh' + b, ib: P.ibF, n: P.nF, clip: g.x0 - 1 + (len + 2) * u }, u < 1 ? { hi: 1, paint: [1, 0.55, 0.22] } : null));      // the channel being made is picked out in orange
      }
      return;
    } else if (key === 'inj') { d.shift = [-(1 - e) * 0.45 * len, 0, 0]; d.alpha *= smooth(p * 4); d.tr = d.alpha < 0.99; }
    else if (/^(ports|body|flange)$/.test(key)) {      // brought in from outside, one after the other
      const c = key === 'flange' ? { cy: 0, cz: 0 } : (S.fitCache && S.fitCache[(d.lead || d.name).slice(4)]) || { cy: 0, cz: 0 }, r = Math.hypot(c.cy, c.cz), u = smooth((p * 1.4 - 0.6 * j / n) / 0.6), far = (1 - u) * g.rmax * 1.6;
      if (!u) return; d.shift = r > 0.15 * g.rmax ? [0, far * c.cy / r, far * c.cz / r] : [-(1 - u) * 0.35 * len, 0, 0];
    }
    list.push(d);
  };
  B.apply = S => {
    const bu = S.bu, i = at(bu), now = bu.steps[i], p = (bu.t - now.t0) / (now.t1 - now.t0), g = S.g;
    let hero = null, edge = null;
    if (now.key === 'done' && !bu.solid) {      // in the Full render look the finished body is wiped over the parts, from the injector to the exit
      hero = S.heroDraws(); const u = smooth(p * 4.5); if (hero && u >= 1) return hero; if (hero) edge = g.x0 - 40 + (g.x1 - g.x0 + 80) * u;
    }
    const order = key => bu.steps.findIndex(s => s.key === key), list = [];
    /* in the coolant step everything else turns faint so the streaks can be seen through it, and comes back at its end */
    const ghost = now.key === 'flow' ? Math.min(smooth((bu.t - now.t0) / 0.8), smooth((now.t1 - bu.t) / 0.8)) : 0;
    const all = solids(S);
    if (all.some(d => stepOf(S, d.name) && order(stepOf(S, d.name)) < 0)) { plan(S); return B.apply(S); }      // a fitting or body piece has only now arrived from the server
    const groups = [], lead = {};
    for (const d of all) if (order(stepOf(S, d.name)) === i) { const m = bu.solid ? group(d.name) : d.name; if (!(m in lead)) { lead[m] = d.name; groups.push(m); } }
    for (const d of all) {
      const k = order(stepOf(S, d.name)); if (k < 0 || k > i || (d.name === 'gas' && i > k) || (bu.solid && now.key === 'done' && HIDDEN.test(d.name))) continue;
      if (d.name === 'gas') d.alpha = 0.7;
      if (edge != null) d.lo = edge;
      if (ghost > 0) { d.alpha *= 1 - ghost * (d.name === 'chw' ? 0.9 : 0.96); d.tr = true; }
      if (d.name === 'gas' && now.key === 'gas' && p < 0.36) continue;
      if (k === i && now.key !== 'done') { const m = bu.solid ? group(d.name) : d.name; d.lead = lead[m]; arrive(S, d, now.key, p, groups.indexOf(m), groups.length, list); } else list.push(d);
    }
    return edge != null ? list.concat(hero.map(d => Object.assign(d, { clip: edge }))) : list;
  };
  B.tick = (S, dt) => {
    const bu = S.bu; if (!bu.playing) return; setTime(S, bu.t + dt); if (bu.t >= TOTAL) { bu.playing = false; S.anim = false; } show(S);
  };

  /* ---- the contour drawn before it is revolved, and the coolant streaks ---- */
  const VS = 'attribute vec3 aP;attribute vec3 aC;uniform mat4 uMVP;varying vec3 vC;void main(){vC=aC;gl_Position=uMVP*vec4(aP,1.0);}';
  const FS = 'precision highp float;varying vec3 vC;void main(){gl_FragColor=vec4(vC,max(vC.r,max(vC.g,vC.b))*0.7);}';
  const hex = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16) / 255);
  /* a flat strip lying on the engine along the points [x, angle, radius, half width, colour], as triangles */
  const ribbon = (out, pts) => {
    const v = (p, side) => { const th = p[1] + side * p[3] / p[2]; out.push(p[0], p[2] * Math.cos(th), p[2] * Math.sin(th), p[4][0], p[4][1], p[4][2]); };
    for (let i = 0; i + 1 < pts.length; i++) { const a = pts[i], b = pts[i + 1]; v(a, -1); v(a, 1); v(b, -1); v(a, 1); v(b, 1); v(b, -1); }
  };
  const strips = (S, m, data) => {
    const gl = S.gl, bu = S.bu; if (!bu.prog) { bu.prog = V.gl.program(gl, VS, FS, ['aP', 'aC']); bu.buf = V.gl.buf(gl, gl.ARRAY_BUFFER, new Float32Array(6), gl.DYNAMIC_DRAW); }
    gl.useProgram(bu.prog.p); gl.uniformMatrix4fv(bu.prog.u.uMVP, false, m.MVP); gl.bindBuffer(gl.ARRAY_BUFFER, bu.buf); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(data), gl.DYNAMIC_DRAW);
    gl.disableVertexAttribArray(2); gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 3, gl.FLOAT, false, 24, 0); gl.enableVertexAttribArray(1); gl.vertexAttribPointer(1, 3, gl.FLOAT, false, 24, 12);
    gl.blendFunc(gl.ONE, gl.ONE); gl.depthMask(false); gl.drawArrays(gl.TRIANGLES, 0, data.length / 6);      // the light adds up where strips overlap
    gl.blendFuncSeparate(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA, gl.ONE, gl.ONE_MINUS_SRC_ALPHA); gl.disableVertexAttribArray(1);
  };
  const scale = () => (A.cmap === 'rainbow' ? C.RAINBOW : C.PERCEPT);
  const streaks = (S, data) => {
    const bu = S.bu, g = S.g, pt = S.particles, r = results(S), pal = scale().map(hex), [lo, hi] = S.tbRange(), now = bu.steps[at(bu)];
    const fade = Math.min(smooth((bu.t - now.t0) / 0.8), smooth((now.t1 - bu.t) / 0.8));
    const value = (k, x) => { const a = r.x, v = r[k]; let i = 1; while (i < a.length - 1 && a[i] < x) i++; const f = Math.max(0, Math.min(1, (x - a[i - 1]) / ((a[i] - a[i - 1]) || 1))); return v[i - 1] + (v[i] - v[i - 1]) * f; };
    const colour = (x, gain) => { const t = Math.max(0, Math.min(1, (value('T_b', x) - lo) / ((hi - lo) || 1))) * (pal.length - 1), i = Math.min(pal.length - 2, Math.floor(t)), f = t - i; return pal[i].map((c, n) => (c + (pal[i + 1][n] - c) * f) * gain * fade); };
    /* the channels themselves, faint */
    for (let b = 0; b < g.nb; b++) {
      const pts = []; for (let s = 0; s < g.n; s += 2) { const c = S.chanAt(TAU * b / g.nb, s, 0.5, 0.5); pts.push([c.x, c.th, c.rho, c.E.wc * 0.32, colour(c.x, 0.16)]); }
      ribbon(data, pts);
    }
    /* a streak is where the coolant has been in the last 0.14 s of the film, so its length is its speed */
    for (let k = 0; k < pt.NP; k += 2) {
      const p = pt.P[k], at_ = Math.max(0, Math.min(g.n - 1, Math.round(p.s))), back = value('velocity', g.x[at_]) * 1000 / pt.slow * 0.14 / pt.mm[at_];
      const core = [], halo = [];
      for (let n = 0; n <= 5; n++) {
        const s = Math.max(p.sg.ia, Math.min(p.sg.ib, p.s - g.flow * back * n / 5)), c = S.chanAt(p.sg.ang, s, p.a, p.b), tail = 1 - n / 5, col = colour(c.x, tail);
        core.push([c.x, c.th, c.rho + 0.1, 0.22 * (0.4 + tail), col.map(v => v * 0.9 + 0.25 * tail * tail * fade)]); halo.push([c.x, c.th, c.rho, 0.9 * (0.3 + tail), col.map(v => v * 0.28)]);
      }
      ribbon(data, halo); ribbon(data, core);
    }
  };
  B.extra = (S, m) => {
    const bu = S.bu, now = bu.steps[at(bu)], g = S.g, p = (bu.t - now.t0) / (now.t1 - now.t0), data = [];
    if (now.key === 'gas') {      // the two halves of the contour, drawn from the injector to the exit, gone once the surface is revolved
      const u = smooth(p / 0.38), gain = 1 - smooth((p - 0.75) * 4);
      for (const th of [0, Math.PI]) {      /* top and bottom as the opening side view sees them */
        const pts = []; for (let i = 0; i < g.n && g.x[i] <= g.x0 + (g.x1 - g.x0) * u; i++) pts.push([g.x[i], th, g.r[i], 0.009 * S.cam.dist, [gain, 0.62 * gain, 0.25 * gain]]);
        /* the strip is turned to face the camera: half width along the radius */
        for (let i = 0; i + 1 < pts.length; i++) { const a = pts[i], b = pts[i + 1], v = (q_, s) => { const rr = q_[2] + s * q_[3] * 0.5; data.push(q_[0], rr * Math.cos(th), rr * Math.sin(th), ...q_[4]); }; v(a, -1); v(a, 1); v(b, -1); v(a, 1); v(b, 1); v(b, -1); }
      }
    } else if (now.key === 'flow' && S.particles && results(S)) streaks(S, data);
    if (data.length) strips(S, m, data);
  };

  /* ---- what the picture says: the step, and in the coolant step what the colours and the speed stand for ---- */
  const text = S => {
    const bu = S.bu, i = at(bu), t = [(i + 1) + ' of ' + bu.steps.length + ': ' + bu.steps[i].label], r = results(S);
    if (bu.steps[i].key === 'flow' && r && S.particles) {
      const v = r.velocity.filter(Number.isFinite), T = S.tbRange();
      t.push('Coolant temperature ' + Math.round(T[0]) + ' to ' + Math.round(T[1]) + ' K, velocity ' + Math.min(...v).toFixed(1) + ' to ' + Math.max(...v).toFixed(1) + ' m/s',
        'Shown ' + Math.round(S.particles.slow) + ' times slower than real' + ((engine.cfg.cooling || []).length > 1 ? ', circuit 1 only' : ''));
    } else if (!r && S.g.nb) t.push('No cooling results yet, so the coolant flow is left out');
    return t;
  };
  const overlay = S => out => {
    const x = out.getContext('2d'), k = out.height / 720, t = text(S), y = out.height - (20 + 22 * t.length) * k;
    x.save(); x.fillStyle = 'rgba(8,11,16,0.72)'; x.fillRect(16 * k, y - 10 * k, 640 * k, (16 + 22 * t.length) * k); x.fillStyle = '#fff'; x.textBaseline = 'top';
    t.forEach((l, n) => { x.font = (n ? 14 : 18) * k + 'px Verdana,sans-serif'; x.fillText(l, 28 * k, y + n * 22 * k); });
    if (S.st.flow) scale().forEach((c, n) => { x.fillStyle = c; x.fillRect((28 + n * 20) * k, y - 22 * k, 20 * k + 1, 8 * k); });
    x.restore();
  };
  const show = S => {
    const el = S.buEl, bu = S.bu; if (!el || !bu) return; const t = text(S);
    q('[data-bu="play"]', el).textContent = bu.playing ? 'Pause' : 'Play'; q('input', el).value = bu.t; q('.v3bu-t', el).textContent = bu.t.toFixed(0) + ' / ' + TOTAL + ' s';
    q('.v3bu-l', el).textContent = t.join('\n'); q('.v3bu-s', el).style.background = S.st.flow ? 'linear-gradient(90deg,' + scale().join(',') + ')' : 'none';
  };

  B.play = (S, playing) => { const bu = S.bu; if (!bu) return; if (playing && bu.t >= TOTAL) setTime(S, 0); bu.playing = S.anim = playing; S.lastT = 0; show(S); S.invalidate(); };
  B.seek = (S, t) => { if (!S.bu) return; setTime(S, t); show(S); S.invalidate(); };
  const bar = S => {
    const el = S.buEl = document.createElement('div'); el.className = 'v3panel v3bu';
    el.innerHTML = '<div class="v3bu-l" role="status"></div><div class="v3bu-s"></div><div class="v3g"><button class="v3b" data-bu="play">Play</button><input type="range" min="0" max="' + TOTAL + '" step="0.1" aria-label="Time in the build-up"><span class="v3bu-t"></span>'
      + '<button class="v3b" data-bu="video">Save video</button><button class="v3b" data-bu="close">Close</button></div>';
    S.root.appendChild(el);
  };
  /* ask the server for every piece the animation will show and wait until the answers stop coming, so that the steps and the framing
     do not change while it plays. A new engine takes up to a minute. */
  B.ready = async (S, stop) => {
    const field = S.fieldId; S.setField('plain'); S.whole = true;      // the pieces are only made for the Plain view
    for (let i = 0, same = 0, n = -1; i < 400 && same < 6 && !(stop && stop()); i++) {
      const hero = !S.hero() || (C.HERO.meshes(() => { }), C.HERO.settled());      // asks for the engine if it has not been asked for
      const H_ = hero && solid(S), m = hero ? S.fitDraws(H_ || undefined, !!H_).length : -1; same = m === n && hero ? same + 1 : 0; n = m;
      await new Promise(r => setTimeout(r, 500));
    }
    S.setField(field); S.whole = false;
  };
  /* switch the viewer to the animation; false when the geometry is not there yet */
  B.start = (S, job) => {
    if (S.bu) return true; if (!S.g || !S.mainMesh || (S.job && S.job !== job)) return false;      // the export panel sets its own job first
    const st = S.st; S.bu = { t: 0, playing: false, was: Object.assign({}, st), field: S.fieldId, cam: Object.assign({}, S.cam, { target: [...S.cam.target] }) };
    Object.assign(st, { liner: true, chan: true, closeout: true, gas: true, inj: true, alpha: 1, axial: false, cross: false, turn: false, flow: false, edges: false });
    S.capKey = null; S.setField('plain'); plan(S); bar(S); setTime(S, 0); show(S); return true;
  };
  B.stop = S => {
    const bu = S.bu; if (!bu) return; if (S.job) S.job.stop = true; S.bu = null; S.anim = false; L.dark = false; if (S.buEl) S.buEl.remove();
    if (bu.prog) { S.gl.deleteProgram(bu.prog.p); V.gl.delBuf(S.gl, bu.buf); }
    const panel = S.st.panel; Object.assign(S.st, bu.was, { panel }); S.cam = bu.cam; S.particles = null; S.capKey = null; S.setField(bu.field); S.invalidate();
  };
  /* the design or its results changed under the animation: keep the time, take the new pieces */
  B.refresh = S => { if (!S.bu) return; S.bu.field = S.fieldId; S.setField('plain'); plan(S); S.bu.size = null; S.particles = null; S.st.flow = false; setTime(S, S.bu.t); show(S); };

  /* about 30 s of 1080p, every frame rendered before it is recorded */
  B.video = async (S, job = {}, o = {}) => {
    const mine = !S.bu; if (mine) await B.ready(S, () => job.stop);
    if (!B.start(S, job)) throw new Error('The 3-D geometry is not ready yet.'); B.play(S, false);
    const t = S.bu.t; S.particles = null;
    try {
      return await L.video(S, job, Object.assign({ frames: TOTAL * FPS, fps: FPS, samples: L.look() === 'full' ? 6 : 3, overlay: overlay(S),
        frame: f => { if (!S.bu) throw new Error('The animation was closed.'); setTime(S, f / FPS); if (S.st.flow) S.stepParticles(1 / FPS); } }, o));
    } finally { if (mine) B.stop(S); else if (S.bu) { S.bu.size = null; B.seek(S, t); }      /* closed by the person: cancelled */ }
  };

  const viewer = e => [V.stageView(), V.resView()].find(S => S && S.root.contains(e.target));
  const begin = async S => { if (!S.bu) await B.ready(S); if (B.start(S)) B.play(S, true); };
  /* from the Make stage: bring up the 3-D view and play, once the geometry is there */
  B.open = () => {
    L.set('full');
    if (A.view !== '3d') C.setView('3d'); else C.drawView();
    let tries = 60; const go = () => { const S = V.stageView(); if (S && S.g && S.mainMesh) begin(S); else if (tries--) setTimeout(go, 500); }; go();
  };
  document.addEventListener('click', e => {
    if (e.target.closest('#mediaBuild')) return void B.open();
    const b = e.target.closest('[data-bu]'); if (!b) return; const S = viewer(e); if (!S) return; const k = b.dataset.bu;
    if (k === 'open') { L.panel(S, false); begin(S); }
    else if (k === 'play') B.play(S, !S.bu.playing);
    else if (k === 'video') { B.play(S, false); L.panel(S, true); const v = q('[data-ex="build"]', S.exp); if (v) v.click(); }
    else if (k === 'close') B.stop(S);
  });
  document.addEventListener('input', e => { if (!e.target.closest || !e.target.closest('.v3bu')) return; const S = viewer(e); if (S && S.bu) { const t = +e.target.value; B.play(S, false); B.seek(S, t); }      /* play() writes the old time back into the slider */ });
})(CAE);
