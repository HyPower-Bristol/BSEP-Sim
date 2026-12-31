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

  /* ---- the body of the live view ---- */
  const got = {};
  let last = null, err = null, timer = 0, busy = null;
  /* the meshes of the design as it stands, or the last ones while new ones are drawn (then `done` runs); null before the first.
     A change is drawn twice: a coarse body at once, then the fine one. */
  const read = d => (d.error ? d : { colour: d.colour, mottle: d.mottle, notes: d.notes || [], meshes: d.meshes.map(m => ({ name: m.name, finish: m.finish, P: data(m.positions, Float32Array), N: data(m.normals, Float32Array), tint: data(m.tint, Float32Array), index: data(m.index, Uint32Array) })) });
  const fetchBody = (key, draft, done) => post('/api/render/body', { config: JSON.parse(key), draft }).catch(e => ({ error: String(e) })).then(r => {
    if (draft && busy !== key) return;      // the design has moved on: no point in the fine one
    const keys = Object.keys(got); if (keys.length > 3 && !got[key]) keys.forEach(k => delete got[k]);
    got[key] = Object.assign(read(r), { key: key + (draft ? ' draft' : ''), draft: draft && !r.error });
    if (!draft && busy === key) busy = null;
    if (draft && r.error) busy = null;
    render(); done && done();
    if (got[key] && got[key].draft) return fetchBody(key, false, done);
  });
  const meshes = done => {
    const key = JSON.stringify(config()), have = got[key];
    if (have) { err = have.error || null; if (!err) last = have; if (!have.draft) return err ? null : last; }
    if (busy !== key) {
      clearTimeout(timer); busy = key;
      timer = setTimeout(() => fetchBody(key, !got[key], done), 150);
      render();
    }
    return last;
  };
  /* one line for the caption of the view */
  const caption = () => (err ? 'Finished body not shown: ' + err : busy ? 'Finished body: drawing ' + (last && last.draft ? 'the detail, about a minute' : last ? 'the change' : 'a draft, a few seconds') : 'Finished body, a look model (not the CAD parts)' + (last ? last.notes.map(n => '\n' + n).join('') : ''));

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
    if (!j) return h + '<div class="hint">A picture takes minutes, a video hours, and up to a day for the 36 s build-up without a graphics card Blender can use. The app stays usable.</div>';
    if (j.state === 'running') h += '<progress max="1" value="' + j.frac + '" style="width:100%"></progress><div class="note" role="status">' + H(j.step) + ', ' + clock(j.seconds) + '</div>';
    if (j.state === 'cancelled') h += '<div class="note" role="status">Cancelled. Nothing was saved.</div>';
    if (j.state === 'failed') h += '<div class="note" role="status">The render failed: <pre style="white-space:pre-wrap">' + H(j.error) + '</pre></div>';
    if (j.state === 'done') h += (j.kind === 'still' ? '<img alt="The full render" src="' + H(j.url) + '" style="max-width:100%;max-height:520px">' : '<video controls loop src="' + H(j.url) + '" style="max-width:100%"></video>')
      + '<div class="note" role="status">Rendered in ' + clock(j.seconds) + '. <a href="' + H(j.url) + '" download="' + H(j.name) + '">Save ' + H(j.name) + '</a></div>';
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
  C.HERO = { meshes, caption, html: () => '<div id="heroBox"></div>', render: () => { shown = ''; render(); refresh(); } };
})(CAE);
