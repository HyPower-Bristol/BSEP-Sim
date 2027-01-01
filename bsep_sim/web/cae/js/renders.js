// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: Results > Renders. The 3-D model of the open design with the field, the view and the parts chosen, and the pictures kept from it. A picture is
   kept in this browser (IndexedDB) with the design it was taken from, its field and its camera, so the same view can be shown again. */
(function (C) {
  const { q, qa, H, A, GL } = C, V3 = C.view3d;
  const R = C.RND = { f: 'T_wg', view: 'iso', list: null, all: false, msg: '' }, FN = { T_wg: 'Hot-wall temperature', T_wc: 'Coolant-side wall temperature', T_b: 'Coolant temperature', q: 'Heat flux', p: 'Coolant pressure' }, VN = [['iso', 'Angle'], ['front', 'Side'], ['side', 'Nozzle end'], ['top', 'Top']];
  /* ---- the store ---- */
  const db = () => new Promise((ok, no) => { if (!window.indexedDB) return no(new Error('This browser keeps no pictures.')); const r = indexedDB.open('bsepCaePictures', 1); r.onupgradeneeded = () => r.result.createObjectStore('pics', { keyPath: 'id', autoIncrement: true }); r.onsuccess = () => ok(r.result); r.onerror = () => no(new Error('The picture store cannot be opened.')); });
  const tx = async (mode, f) => { const d = await db(); try { return await new Promise((ok, no) => { const t = d.transaction('pics', mode), r = f(t.objectStore('pics')); t.oncomplete = () => ok(r && r.result); t.onerror = t.onabort = () => no(new Error('The picture could not be kept. The browser may be out of space.')); }); } finally { d.close(); } };
  const load = async () => { try { R.list = await tx('readonly', s => s.getAll()); R.msg = ''; } catch (e) { R.list = []; R.msg = e.message; } C.renderTree(); redraw(); };
  const name = () => (engine.cfg && engine.cfg.name) || 'design', here = () => (R.list || []).filter(p => p.design === name()), on = () => A.emb && A.emb.page === 'r:renders', redraw = () => { if (on()) C.resRender(); }, S = () => (V3.resView ? V3.resView() : null);
  const blob = s => new Promise(ok => { s.lodUntil = 0; s.draw(); s.compose().toBlob(ok, 'image/png'); });
  const take = async title => {
    const s = S(); if (!s || !s.g || !s.gl) { C.log('The 3-D model is not ready yet.', 'w'); return; } const b = await blob(s); if (!b) return; const st = Object.assign({}, s.st, { panel: false }), cam = clone(s.cam);
    try { await tx('readwrite', o => o.add({ design: name(), key: engine.key(), title: title || FN[R.f] + ', ' + (VN.find(v => v[0] === R.view) || [0, 'own view'])[1].toLowerCase(), when: Date.now(), f: R.f, st, cam, blob: b })); C.log('Picture kept: ' + (title || FN[R.f]) + '.', 'k'); } catch (e) { C.log(e.message, 'e'); }
  };
  const field = id => { R.f = id; const h = q('#rnBox'); if (h) V3.results(h, id, setF); }, setF = id => { if (FN[id]) { R.f = id; redraw(); } };
  /* five pictures of the open design: each field once, then the channels without the outer wall */
  const setOf = async () => {
    const s = S(); if (!s || !s.g) { C.log('The 3-D model is not ready yet.', 'w'); return; } R.busy = true; redraw(); const st0 = Object.assign({}, s.st), f0 = R.f, cam0 = clone(s.cam);
    try { for (const [f, view, o, t] of [['T_wg', 'iso', { closeout: true, alpha: .35, axial: false }, 'Hot-wall temperature'], ['T_wg', 'front', { axial: true, closeout: true, alpha: 1 }, 'Hot-wall temperature, cut open'], ['T_b', 'iso', { closeout: false, axial: false }, 'Coolant temperature, outer wall off'], ['q', 'front', { axial: true, closeout: true, alpha: 1 }, 'Heat flux, cut open'], ['p', 'iso', { closeout: false, axial: false }, 'Coolant pressure, outer wall off']]) { field(f); Object.assign(s.st, o); s.capKey = null; s.setView(view); await new Promise(r => setTimeout(r, 120)); await take(t); } }
    finally { Object.assign(s.st, st0); s.cam = cam0; s.capKey = null; R.busy = false; field(f0); s.invalidate(); await load(); }
  };
  const again = p => { const s = S(); if (!s) return; field(p.f); Object.assign(s.st, p.st, { panel: s.st.panel }); s.cam = clone(p.cam); s.capKey = null; R.view = ''; s.syncPanel(); s.invalidate(); redraw(); const b = q('#rnBox'); if (b) C.scrollToEl(b); };
  const page = () => {
    if (!(engine.cfg.cooling || []).length) return { html: '<div class="empty">The 3-D model needs a cooling circuit.</div>' }; if (R.list === null) { R.list = []; load(); } const s = S(), hid = s && !s.st.closeout, cut = s && s.st.axial, l = R.all ? R.list : here(), seg = (id, a, now) => '<div class="seg" id="' + id + '">' + a.map(x => '<button data-v="' + x[0] + '" class="' + (x[0] === now ? 'on' : '') + '">' + x[1] + '</button>').join('') + '</div>';
    (R.urls || []).forEach(u => URL.revokeObjectURL(u)); R.urls = [];
    return { html: C.card('sec-renders', 'fig-anim-section', '3-D model', 'drag to turn, click and wheel to zoom', '<div class="htools act">' + seg('rnF', Object.entries(FN), R.f) + '</div><div class="htools act">' + seg('rnV', VN, R.view) + '<label class="ck"><input type="checkbox" id="rnO"' + (hid ? '' : ' checked') + '> Outer wall</label><label class="ck"><input type="checkbox" id="rnC"' + (cut ? ' checked' : '') + '> Cut open</label><button class="bt sm def" id="rnTake">Keep this picture</button><button class="bt sm" id="rnSet"' + (R.busy ? ' disabled' : '') + '>' + (R.busy ? 'Taking pictures' : 'Take a set of five') + '</button></div><div class="v3big" id="rnBox"></div>')
      + C.card('sec-pics', 'fig-anim-section', 'Kept pictures', R.all ? 'every design' : H(name()), '<div class="act"><label class="ck"><input type="checkbox" id="rnAll"' + (R.all ? ' checked' : '') + '> Every design</label><span class="hint">Kept in this browser.</span></div>' + (R.msg ? '<div class="banner bad">' + GL.fail + '<span>' + H(R.msg) + '</span></div>' : '') + (l.length ? '<div class="rngal">' + l.slice().reverse().map(p => { const u = URL.createObjectURL(p.blob); R.urls.push(u); return '<figure><img src="' + u + '" alt="' + H(p.title) + '"><figcaption><b>' + H(p.title) + '</b><span>' + H(R.all ? p.design + ', ' : '') + H(new Date(p.when).toLocaleString()) + (p.design === name() && p.key !== engine.key() ? ', <em>the design has changed since</em>' : '') + '</span><span class="act"><button class="bt sm" data-rnv="' + p.id + '">Show this view</button><button class="bt sm" data-rnd="' + p.id + '">Save as PNG</button><button class="bt sm" data-rnx="' + p.id + '">Delete</button></span></figcaption></figure>'; }).join('') + '</div>' : '<div class="empty">No picture kept yet.</div>')),
      draw: () => { const h = q('#rnBox'); if (h && V3) V3.results(h, R.f, setF); } };
  };
  C.resPage('r:renders', 'Results: Renders', page, 'cooling'); { const l = C.STATE.RESULTS, i = l.findIndex(x => x.emb === 'r:wall3d'); l.splice(i + 1, 0, { id: 'R.2p', label: 'Renders', emb: 'r:renders' }); }
  document.addEventListener('click', async e => {
    if (!on()) return; const b = e.target.closest('button'); if (!b) return; const D = b.dataset, par = b.parentElement && b.parentElement.id, get = id => R.list.find(p => p.id === +id);
    if (par === 'rnF') { field(D.v); redraw(); } if (par === 'rnV') { R.view = D.v; const s = S(); if (s) s.setView(D.v); redraw(); } if (b.id === 'rnTake') { await take(); await load(); } if (b.id === 'rnSet') setOf();
    if (D.rnv) again(get(D.rnv)); if (D.rnd) { const p = get(D.rnd); saveBlob(p.blob, (p.design + '_' + p.title).replace(/\W+/g, '_') + '.png'); } if (D.rnx) { await tx('readwrite', o => o.delete(+D.rnx)).catch(x => C.log(x.message, 'e')); await load(); }
  });
  document.addEventListener('change', e => { if (!on()) return; const s = S(), t = e.target; if (t.id === 'rnAll') { R.all = t.checked; redraw(); } if (s && t.id === 'rnO') s.setCheck('closeout', t.checked); if (s && t.id === 'rnC') s.setCheck('axial', t.checked); });
})(CAE);
