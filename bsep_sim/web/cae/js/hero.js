// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* The full render in the app (/api/render): the finished engine that the 3-D view draws in the Full render look, and pictures and turntable videos of it
   made by Blender, on Make > Pictures and video. view3d.js calls meshes(). */
(function (C) {
  const { q, H, A } = C;
  const NOTE = 'A look model of the finished engine, with its mount, ribs, flange and fittings, for pictures only. CAD parts do not build this shape, nothing decorative on it is strength checked and no result changes.';
  const data = (s, T) => new T(Uint8Array.from(atob(s), c => c.charCodeAt(0)).buffer);
  const post = (url, body) => fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }).then(r => r.json());
  const config = () => Object.assign({}, engine.cfg, { look: undefined });

  /* ---- the finished engine of the live view ---- */
  const PAGE = Math.random().toString(36).slice(2);      // this window: another one may draw another design
  const got = {}, shapes = {};      // shape -> meshes, and design -> shape: a change that does not touch the shape needs no new engine
  let last = null, err = null, timer = 0, busy = null, stage = '';
  const full = () => C.view3d.looks.look() === 'full';
  const read = d => ({ key: d.shape + (d.draft ? ' draft' : ''), shape: d.shape, draft: d.draft, solid: d.solid, colour: d.colour, mottle: d.mottle, notes: d.notes || [], meshes: d.meshes.map(m => ({ name: m.name, finish: m.finish, P: data(m.positions, Float32Array), N: data(m.normals, Float32Array), tint: data(m.tint, Float32Array), index: data(m.index, Uint32Array) })) });
  /* every picture that asked is drawn again: the main view and the close-ups of a page wait for the same engine */
  const ask = async me => {
    const done = () => { const l = me.wait; me.wait = new Set(); l.forEach(f => f && f()); };
    const key = me.key;
    const post_ = o => post('/api/render/body', Object.assign({ config: JSON.parse(key), page: PAGE }, o)).then(r => { if (r.error) throw new Error(r.error); return r; });
    const keep = (r, draft) => { const ks = Object.keys(got); if (ks.length > 3) ks.forEach(k => { if (got[k] !== last) delete got[k]; }); got[r.shape] = read(Object.assign({ draft }, r)); };
    try {
      stage = ''; const s = shapes[key] || (shapes[key] = (await post_({ peek: true })).shape); if (busy !== me) return;
      if (!got[s] || got[s].draft) {
        if (full() && !got[s]) { stage = 'a draft, a few seconds'; render(); done(); keep(await post_({ draft: true }), true); if (busy !== me) return; }
        stage = 'the detail, up to a minute'; render(); done(); keep(await post_({}), false);
      }
      err = null;
    } catch (e) { if (busy === me) err = [key, e.message]; }
    if (busy === me) busy = null;
    render(); done();
  };
  /* The finished engine of the design as it stands, or null. The Full render look keeps the last one, or a draft, while a new one is made.
     The Metal look has the engine's own parts to show, which follow a change at once, so there an engine of another shape is never drawn. */
  const meshes = done => {
    const key = JSON.stringify(config()), s = shapes[key], have = s && got[s];
    if (have) last = have;
    if ((!have || have.draft) && busy && busy.key === key) busy.wait.add(done);
    if ((!have || have.draft) && !(busy && busy.key === key) && !(err && err[0] === key)) { clearTimeout(timer); const me = busy = { key, wait: new Set([done]) }; stage = ''; timer = setTimeout(() => ask(me), full() ? 150 : 600); }
    if (full()) return err && err[0] === key ? null : last;
    const M = s ? have : last;      // until the server has named the shape it is most likely the same one
    return M && M.solid && !M.draft ? M : null;
  };
  /* one line for the caption of the view */
  const caption = () => (err ? 'Finished engine not shown: ' + err[1] : busy && stage ? 'Finished engine: drawing ' + stage : !last ? 'Finished engine: starting' : (last && !last.solid && !full() ? 'Parts of the engine' : 'Finished engine, a look model (not the CAD parts)') + (last ? last.notes.map(n => '\n' + n).join('') : ''));

  /* ---- renders ---- */
  let st = null, poll = 0, failed = null;
  const running = () => st && st.job && st.job.state === 'running';
  const refresh = () => fetch('/api/render').then(r => r.json()).then(d => { st = d; }, e => { failed = String(e); }).then(() => { render(); clearTimeout(poll); if (running()) poll = setTimeout(refresh, 1000); });
  const act = (url, body) => { failed = null; post(url, body).then(d => { if (d.error) failed = d.error; }, e => { failed = String(e); }).then(refresh); };
  const clock = s => Math.floor(s / 60) + ' min ' + (s % 60) + ' s';
  const html = () => {
    const look = C.view3d.looks.look(), j = st && st.job;
    let h = '<div style="margin-top:10px"><b>Full render with Blender</b></div><div class="hint">Path traced, with the finished body. ' + H(NOTE) + '</div>';
    if (!st) return h + '<div class="hint">Looking for Blender.</div>';
    if (!st.blender) return h + '<div class="note">' + H(st.how) + '</div><div class="act"><button class="bt sm" data-hero="check">Check again</button></div>';
    if (look !== 'full') h += '<div class="act"><button class="bt sm" data-hero="look">Show the finished body in the 3-D view</button></div>';
    h += '<div class="act"><button class="bt sm def" data-hero="still"' + (running() ? ' disabled' : '') + '>Render picture</button><button class="bt sm" data-hero="turntable"' + (running() ? ' disabled' : '') + '>Render turntable video</button><button class="bt sm" data-hero="build"' + (running() ? ' disabled' : '') + '>Render build-up video</button>'
      + (running() ? '<button class="bt sm" data-hero="cancel">Cancel</button>' : '') + '</div>';
    if (failed) h += '<div class="note">' + H(failed) + '</div>';
    if (!j) return h + '<div class="hint">A picture takes minutes, a video hours, and up to a day for the 50 s build-up without a graphics card Blender can use. The app stays usable.</div>';
    if (j.state === 'running') h += '<progress max="1" value="' + j.frac + '" style="width:100%"></progress><div class="note" role="status">' + H(j.step) + ', ' + clock(j.seconds) + '</div>';
    if (j.state === 'cancelled') h += '<div class="note" role="status">Cancelled. Nothing was saved.</div>';
    if (j.state === 'failed') h += '<div class="note" role="status">The render failed: <pre style="white-space:pre-wrap">' + H(j.error) + '</pre></div>';
    if (j.state === 'done') h += (j.kind === 'still' ? '<img alt="The full render" src="' + H(j.url) + '" style="max-width:100%;max-height:520px">' : '<video controls loop src="' + H(j.url) + '" style="max-width:100%"></video>')
      + '<div class="note" role="status">Rendered in ' + clock(j.seconds) + '. <a href="' + H(j.url) + '" download="' + H(j.name) + '">Save ' + H(j.name) + '</a></div>';
    if ((j.notes || []).length) h += '<div class="banner" id="heroNotes">' + C.GL.warn + '<span>Not in the picture as designed: ' + H(j.notes.map(n => n.replace(/\.$/, '')).join('. ')) + '.</span></div>';
    return h;
  };
  let shown = '';
  const render = () => { const box = q('#heroBox'); if (!box || !engine.cfg) return; const h = html(); if (h !== shown || !box.firstChild) box.innerHTML = shown = h; };
  document.addEventListener('click', e => {
    const b = e.target.closest('[data-hero]'); if (!b) return; const k = b.dataset.hero;
    if (k === 'check') { st = null; render(); return void refresh(); }
    if (k === 'look') { C.view3d.looks.set('full'); if (A.view !== '3d') C.setView('3d'); else C.drawView(); return; }
    act(k === 'cancel' ? '/api/render/cancel' : '/api/render', k === 'cancel' ? {} : { config: config(), kind: k });
  });
  const settled = () => { const key = JSON.stringify(config()); return !!((err && err[0] === key) || (shapes[key] && got[shapes[key]] && !got[shapes[key]].draft)); };
  C.HERO = { meshes, settled, caption, html: () => '<div id="heroBox"></div>', render: () => { shown = ''; render(); refresh(); } };
})(CAE);
