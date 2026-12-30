// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* The build-up animation of the 3-D view: the engine of the open design appears piece by piece, then the coolant runs through its channels, then
   the rest is fitted. view3d.js calls apply() from drawList() and tick() from frame(); looks.js records it. Nothing here computes a result: the
   flow takes its speed and colour from the cooling results (view3d.js stepParticles) and is left out when there are none. */
(function (C) {
  const { H, A, q } = C, V = C.view3d, L = V.looks, B = V.build = {};
  const TOTAL = 30, FPS = 30, ORBIT = 0.045;
  /* key, seconds (scaled to TOTAL over the steps this design has), label, the draws that appear in the step */
  const STEPS = [
    ['gas', 2.5, 'Gas contour', /^gas$/], ['liner', 3, 'Inner wall', /^hot$/], ['chan', 4, 'Cooling channels', /^chw$/], ['rib', 2.5, 'Ribs between the channels', /^rib$/],
    ['outer', 3, 'Outer wall and channel manifolds', /^(cli|clo|man_[ab])$/], ['inj', 2, 'Injector plate', /^inj$/], ['flow', 8, 'Coolant flow', null],
    ['ports', 2.5, 'Ports and fuel outlet', /^fit-(inlet|outlet|line|manifold)$/], ['eng', 2, 'Engraving', /^fit-eng-/], ['body', 3, 'Flange, ribs and mounts', /^fit-/], ['done', 4, 'Finished engine', null]
  ];
  const stepOf = name => { const s = STEPS.find(s_ => s_[3] && s_[3].test(name)); return s ? s[0] : null; };
  const smooth = v => { v = Math.max(0, Math.min(1, v)); return v * v * (3 - 2 * v); };
  const results = S => S.model && S.model.L && S.g && S.g.nb ? S.model.L : null;

  /* every solid of the design, with the cuts and the part switches of the options panel ignored (they are put back by stop()) */
  const solids = S => S.partDraws().concat(S.fitDraws());
  const plan = S => {
    const have = new Set(solids(S).map(d => stepOf(d.name)));
    const steps = STEPS.filter(s => (s[0] === 'flow' ? results(S) : s[0] === 'done' || have.has(s[0])));
    const k = TOTAL / steps.reduce((a, s) => a + s[1], 0); let t = 0;
    S.bu.steps = steps.map(s => ({ key: s[0], label: s[2], t0: t, t1: (t += s[1] * k) }));
  };
  const at = bu => { const i = bu.steps.findIndex(s => bu.t < s.t1); return i < 0 ? bu.steps.length - 1 : i; };
  const setTime = (S, t) => {
    const bu = S.bu; bu.t = Math.max(0, Math.min(TOTAL, t)); const flow = bu.steps[at(bu)].key === 'flow';
    if (flow !== S.st.flow) { S.st.flow = flow; S.particles = null; }
    if (flow && !S.particles) S.stepParticles(0);
  };

  B.apply = S => {
    const bu = S.bu, i = at(bu), now = bu.steps[i], p = (bu.t - now.t0) / (now.t1 - now.t0), g = S.g;
    if (now.key === 'done') { const hero = S.heroDraws(); if (hero) return hero; }
    const order = key => bu.steps.findIndex(s => s.key === key), list = [];
    /* in the coolant step everything else turns faint so the channels can be seen through, and comes back at its end */
    const ghost = now.key === 'flow' ? Math.min(smooth((bu.t - now.t0) / 0.8), smooth((now.t1 - bu.t) / 0.8)) : 0;
    const all = solids(S);
    if (all.some(d => stepOf(d.name) && order(stepOf(d.name)) < 0)) { plan(S); return B.apply(S); }      // a fitting or body piece has only now arrived from the server
    for (const d of all) {
      const k = order(stepOf(d.name)); if (k < 0 || k > i || (d.name === 'gas' && i > k)) continue;
      if (k === i) { const e = S.fitCache && S.fitCache[d.name.slice(4)], x0 = e ? e.x0 : g.x0 - 30, x1 = e ? e.x1 : g.x1 + 30; d.clip = x0 + (x1 - x0) * smooth(p * 1.25); }
      if (ghost > 0) { d.alpha *= 1 - ghost * (d.name === 'chw' ? 0.8 : 0.93); d.tr = true; }
      if (d.name === 'gas') d.alpha = 0.7;
      list.push(d);
    }
    return list;
  };
  B.tick = (S, dt) => {
    const bu = S.bu; if (!bu.playing) return; S.cam.yaw -= dt * ORBIT; setTime(S, bu.t + dt); if (bu.t >= TOTAL) { bu.playing = false; S.anim = false; } show(S);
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
  const scale = () => (A.cmap === 'rainbow' ? C.RAINBOW : C.PERCEPT);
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
     do not change while it plays. The finished body of the Full render look takes a few seconds. */
  B.ready = async (S, stop) => {
    const field = S.fieldId; S.setField('plain');      // the pieces are only made for the Plain view
    for (let i = 0, same = 0, n = -1; i < 120 && same < 6 && !(stop && stop()); i++) {
      const hero = !S.hero() || (C.HERO.meshes(() => { }) && !/drawing/.test(C.HERO.caption()));      // asks for the body if it has not been asked for
      const m = hero ? S.fitDraws().length : -1; same = m === n && hero ? same + 1 : 0; n = m;
      await new Promise(r => setTimeout(r, 500));
    }
    S.setField(field);
  };
  /* switch the viewer to the animation; false when the geometry is not there yet */
  B.start = S => {
    if (S.bu) return true; if (!S.g || !S.mainMesh || S.job) return false;
    const st = S.st; S.bu = { t: 0, playing: false, was: Object.assign({}, st), field: S.fieldId, alpha: st.alpha };
    Object.assign(st, { liner: true, chan: true, closeout: true, gas: true, inj: true, alpha: 1, axial: false, cross: false, turn: false, flow: false, edges: false });
    S.capKey = null; S.setField('plain'); plan(S); bar(S); S.fit(); S.cam.dist *= 1.15; S.cam.target[1] -= 0.14 * S.halfH();      /* clear of the bar */ setTime(S, 0); show(S); return true;
  };
  B.stop = S => {
    const bu = S.bu; if (!bu) return; if (S.job) S.job.stop = true; S.bu = null; S.anim = false; if (S.buEl) S.buEl.remove();
    const panel = S.st.panel; Object.assign(S.st, bu.was, { panel }); S.particles = null; S.capKey = null; S.setField(bu.field); S.invalidate();
  };
  /* the design or its results changed under the animation: keep the time, take the new pieces */
  B.refresh = S => { if (!S.bu) return; S.bu.field = S.fieldId; S.setField('plain'); plan(S); S.particles = null; S.st.flow = false; setTime(S, S.bu.t); show(S); };

  /* about 30 s of 1080p, every frame rendered before it is recorded */
  B.video = async (S, job = {}, o = {}) => {
    const mine = !S.bu; if (mine) await B.ready(S, () => job.stop);
    if (!B.start(S)) throw new Error('The 3-D geometry is not ready yet.'); B.play(S, false);
    const t = S.bu.t; S.particles = null;
    try {
      return await L.video(S, job, Object.assign({ frames: TOTAL * FPS, fps: FPS, samples: L.look() === 'full' ? 4 : 2, overlay: overlay(S),
        frame: (f, yaw) => { if (!S.bu) throw new Error('The animation was closed.'); S.cam.yaw = yaw - ORBIT * f / FPS; setTime(S, f / FPS); if (S.st.flow) S.stepParticles(1 / FPS); } }, o));
    } finally { if (mine) B.stop(S); else B.seek(S, t); }
  };

  const viewer = e => [V.stageView(), V.resView()].find(S => S && S.root.contains(e.target));
  const begin = async S => { if (!S.bu) await B.ready(S); if (B.start(S)) B.play(S, true); };
  /* from the Make stage: bring up the 3-D view and play, once the geometry is there */
  B.open = () => {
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
