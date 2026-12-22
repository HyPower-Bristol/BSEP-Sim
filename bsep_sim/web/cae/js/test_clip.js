// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE Test mode, last card of T9 Test data: a camera clip on the clock of the record. The clip stays in the browser: only its header goes to the task testdata_clip
   (bsep_sim/data/camera.py, docs/models/camera-clip.md), which gives the frame times, the fit and the markers. */
(function (C) {
  const { q, H, GL, A } = C, TM = C.TM, K = {};
  const reset = () => { if (K.url) URL.revokeObjectURL(K.url); Object.assign(K, { name: '', url: null, head: null, d: null, err: '', pairs: [], marks: [], slow: null, now: 0, busy: '', first: 0, run: 0 }); }; reset();
  const on = () => A.mode === 'test' && A.node === 'T9', vid = () => q('#cpV'), s3 = v => fmt(v, 3);
  /* the header: the moov box of an MP4 or MOV, found by walking over the boxes without reading them, or the start of an AVI */
  const cut = async f => {
    const get = async (a, n) => new DataView(await f.slice(a, a + n).arrayBuffer()), kind = (d, i) => String.fromCharCode(d.getUint8(i), d.getUint8(i + 1), d.getUint8(i + 2), d.getUint8(i + 3)); let d = await get(0, 16); if (d.byteLength < 16) throw new Error('The file is empty.'); if (kind(d, 0) === 'RIFF') return f.slice(0, 1 << 16);
    for (let at = 0; at + 8 <= f.size;) { d = await get(at, 16); let n = d.getUint32(0); const k = kind(d, 4); if (n === 1 && d.byteLength === 16) n = Number(d.getBigUint64(8)); else if (n === 0) n = f.size - at; if (n < 8) break; if (k === 'moov') { if (n > 24e6) throw new Error('The header of the clip is too large.'); return f.slice(at, at + n); } at += n; }
    throw new Error('This is no MP4, MOV or AVI file, or its header is missing.');
  };
  const store = async (blob, name) => { const r = await fetch('/api/upload?name=' + encodeURIComponent(name.replace(/\.[^.]*$/, '') + '.clip'), { method: 'POST', body: blob }), j = await r.json(); if (!r.ok) throw new Error((j.error || {}).message || 'The header could not be stored.'); return j.path; };
  const ask = async () => {
    if (!K.head) return; const run = ++K.run; K.err = ''; try { const d = await engine.run('testdata_clip', Object.assign(TM.tdParams(), { clip: K.head, pairs: K.pairs, marks: K.marks }, K.slow == null ? {} : { slow: K.slow })); if (run === K.run) K.d = d; } catch (e) { if (e.superseded || run !== K.run) return; K.err = e.message.replace(/^[A-Za-z_.]+: /, ''); if (K.d) { K.d.fit = null; K.d.marks = []; } } side();
  };
  /* frames */
  const at = c => { const t = K.d ? K.d.t : []; let a = 0, b = t.length - 1; while (a < b) { const m = (a + b + 1) >> 1; if (t[m] <= c + 1e-4) a = m; else b = m - 1; } return a; };
  const mid = k => { const t = K.d.t; return t[k] + (k + 1 < t.length ? (t[k + 1] - t[k]) / 2 : K.d.step / 2); };
  const rec = c => { const f = K.d && K.d.fit; return f ? f.offset + f.rate * c : null; };
  const set = k => { if (!K.d) return; k = Math.max(0, Math.min(K.d.t.length - 1, k)); K.now = K.d.t[k]; const v = vid(); if (v && v.readyState) v.currentTime = Math.min(mid(k), v.duration || 1e9); tell(); };
  const tell = () => { const o = q('#cpT'), r = rec(K.now); if (o) o.innerHTML = 'Frame ' + (K.d ? at(K.now) + 1 : 0) + ', clip <b>' + s3(K.now) + '</b> s' + (r == null ? '' : ', record <b>' + s3(r) + '</b> s'); (TM.tdCh || []).forEach(c => { if (c) c.upd(r, null, false); }); };
  /* a jump is done when the new picture is there: `seeked` alone can come before it is drawn. A jump inside the same frame draws nothing, hence the short wait */
  const seek = (v, t) => new Promise(ok => { let end = 0, w; const go = () => { if (!end) { end = 1; clearTimeout(w); v.removeEventListener('seeked', soon); ok(); } }, soon = () => { clearTimeout(w); w = setTimeout(go, v.requestVideoFrameCallback ? 250 : 60); }; w = setTimeout(go, 2000); if (v.requestVideoFrameCallback) v.requestVideoFrameCallback((_, m) => { if (Math.abs(m.mediaTime - t) < 1.5 * K.d.step || !v.seeking) go(); }); v.addEventListener('seeked', soon); v.currentTime = t; });
  /* first frame brighter than a tenth of the rise: 60 looks along the clip, then frame by frame between the last dark one and the first bright one */
  const flash = async () => {
    const v = vid(), cv = document.createElement('canvas'), g = cv.getContext('2d', { willReadFrequently: true }), n = K.d.t.length; cv.width = 64; cv.height = 48; v.pause(); K.busy = 'Looking for the flash.'; side();
    const look = async k => { await seek(v, mid(k)); g.drawImage(v, 0, 0, 64, 48); const p = g.getImageData(0, 0, 64, 48).data; let s = 0; for (let i = 0; i < p.length; i += 4) s += p[i] + p[i + 1] + p[i + 2]; return s / (3 * 64 * 48); };
    let hit = null; try { const ks = [...new Set(Array.from({ length: 60 }, (_, i) => Math.round(i * (n - 1) / 59)))], y = []; for (const k of ks) y.push(await look(k)); const base = y.slice(0, 3).sort((a, b) => a - b)[1], top = Math.max(...y), lim = base + 0.1 * (top - base), j = y.findIndex(u => u > lim); if (top - base > 4 && j > 0) { for (let k = ks[j - 1] + 1; k <= ks[j]; k++) if (await look(k) > lim) { hit = k; break; } } } catch (e) { }
    K.busy = hit == null ? 'No flash is found. Step to it by hand.' : 'The first bright frame is shown. Check it, then tie it to an event.'; side(); if (hit != null) set(hit);
  };
  const side = () => {
    const o = q('#cpS'), d = K.d; if (!o) return; if (!K.head) { o.innerHTML = K.err ? '<div class="banner bad">' + GL.fail + '<span>' + H(K.err) + '</span></div>' : ''; return; } if (!d && !K.err) { o.innerHTML = C.waitBox(GL.running + ' Reading the frame times'); return; } const f = d && d.fit, ev = d ? Object.entries(d.events) : [], used = K.pairs.map(p => p.name);
    o.innerHTML = (K.err ? '<div class="banner">' + GL.need + '<span>' + H(K.err) + '</span></div>' : '') + (d ? '<div class="hint">' + H(K.name) + ': ' + d.frames + ' frames in ' + s3(d.length) + ' s, one each ' + sig(1e3 * d.step, 3) + ' ms, ' + H(d.codec) + ' ' + d.size.join(' × ') + (d.created ? ', made ' + H(d.created) + ' UTC by the clock of the camera' : '') + '</div>' : '')
      + '<div class="act">This frame is the first that shows <select id="cpE">' + ev.map(e => '<option value="' + H(e[0]) + '"' + (used.includes(e[0]) ? ' disabled' : '') + '>' + H(e[0]) + ', ' + s3(e[1]) + ' s</option>').join('') + '<option value="">another event of the record</option></select> <input class="txt" id="cpR" style="width:60px;text-align:right" placeholder="time, s" aria-label="time in the record"' + (ev.length ? ' hidden' : '') + '> <button class="bt sm def" id="cpTie">Tie</button></div>'
      + (f ? TM.standTable(['Event', 'Clip, s', 'Record, s', 'Off, ms', 'Allowed, ms', ''], f.pairs.map((p, i) => [H(p.name), s3(p.clip), s3(p.record), fmt(Math.abs(p.left) < 5e-5 ? 0 : 1e3 * p.left, 1), fmt(1e3 * p.error, 1), '<button class="bt sm" data-cpx="' + i + '" aria-label="Remove">✕</button>'])) + '<div class="hint">Record time = ' + s3(f.offset) + ' s + ' + sig(f.rate, 6) + ' × clip time</div>' : K.pairs.length ? '<div class="act">' + K.pairs.map((p, i) => H(p.name) + ' <button class="bt sm" data-cpx="' + i + '" aria-label="Remove">✕</button>').join(' ') + '</div>' : '')
      + '<div class="act">The clip plays <input class="txt" id="cpSl" style="width:46px;text-align:right" value="' + (K.slow == null ? '' : K.slow) + '" placeholder="1" aria-label="times slower than life"> times slower than life</div>'
      + '<div class="act">This frame is the first that shows <input class="txt" id="cpN" style="width:150px" placeholder="what the camera sees" aria-label="marker name"> <button class="bt sm" id="cpAdd"' + (f ? '' : ' disabled') + '>Add to the events</button></div>'
      + (d && d.marks.length ? TM.standTable(['Seen by the camera', 'Record, s', 'Error, ms', ''], d.marks.map((m, i) => [H(m.name.replace(/^Camera: /, '')), s3(m.t), '±' + fmt(1e3 * m.error, 0) + (m.inside ? '' : ', outside the pairs'), '<button class="bt sm" data-cpm="' + i + '" aria-label="Remove">✕</button>'])) + '<div class="act"><button class="bt sm def" id="cpPut">Put them on the traces</button></div>' : '')
      + '<div class="hint" id="cpMsg">' + H(K.busy) + '</div>' + (d && d.flags.length ? '<ul class="flagl">' + d.flags.map(x => '<li>' + H(C.unitText(x)) + '</li>').join('') + '</ul>' : ''); tell();
  };
  TM.tdClip = {
    reset, html: () => TM.card('sec-tdclip', 'camera-clip', 'Camera clip', 'the clip stays in this browser', '<div class="act"><button class="bt sm" id="cpOpen">Choose a clip</button><input type="file" id="cpF" accept="video/mp4,video/quicktime,.mp4,.mov,.m4v,.avi" hidden></div><div id="cpP"></div><div id="cpS"></div>'),
    update() { const p = q('#cpP'); if (!p) return; if (K.url && K.d && !vid()) { p.innerHTML = '<video id="cpV" muted playsinline controls preload="auto" style="width:min(100%,520px);max-height:340px;background:#000"></video><div class="act"><button class="bt sm" id="cpB">Frame back</button><button class="bt sm" id="cpFw">Frame on</button><button class="bt sm" id="cpFl">Find the flash</button><span id="cpT"></span></div>'; const v = vid(); v.src = K.url; const back = K.now; v.onerror = () => { K.busy = 'This browser cannot show the clip. Its frame times are read: step through it with the buttons, beside a player that can.'; v.hidden = true; q('#cpFl').hidden = true; side(); }; v.onloadeddata = () => { if (back) set(at(back)); };
        const see = (_, m) => { if (vid() !== v) return; if (!v.seeking && K.d) { K.now = K.d.t[at(m.mediaTime)]; tell(); } v.requestVideoFrameCallback(see); }; if (v.requestVideoFrameCallback) v.requestVideoFrameCallback(see); else v.ontimeupdate = () => { if (K.d) { K.now = K.d.t[at(v.currentTime)]; tell(); } }; side(); } else tell(); },
    show(t) { const f = K.d && K.d.fit; if (f) set(at((t - f.offset) / f.rate)); }
  };
  const msg = t => { K.busy = t; const m = q('#cpMsg'); if (m) m.textContent = t; };
  document.addEventListener('change', async e => {
    if (!on()) return; const el = e.target; if (el.id === 'cpE') { q('#cpR').hidden = el.value !== ''; return; } if (el.id === 'cpSl') { const x = el.value.trim() === '' ? null : num(el.value), bad = x !== null && !(isNum(x) && x > 0); el.classList.toggle('bad', bad); if (!bad) { K.slow = x; ask(); } return; }
    if (el.id !== 'cpF' || !el.files[0]) return; const f = el.files[0]; el.value = ''; reset(); q('#cpP').innerHTML = ''; try { K.head = await store(await cut(f), f.name); K.name = f.name; K.url = URL.createObjectURL(f); side(); await ask(); if (!K.d) { K.head = null; K.url = null; } } catch (er) { K.err = er.message; K.head = null; } side(); TM.tdClip.update();
  });
  document.addEventListener('click', e => {
    if (!on()) return; const b = e.target.closest('button'); if (!b) return; const id = b.id;
    if (id === 'cpOpen') q('#cpF').click(); if (id === 'cpB') { vid().pause(); set(at(K.now) - 1); } if (id === 'cpFw') { vid().pause(); set(at(K.now) + 1); } if (id === 'cpFl') flash();
    if (id === 'cpTie') { const n = q('#cpE').value, r = n ? K.d.events[n] : num(q('#cpR').value); if (!isNum(r)) return msg('Enter the time of the event in the record.'); if (at(K.now) === 0) return msg('An event in the first frame has no known time. Step to a later one.'); K.pairs.push({ clip: K.now, record: r, name: n || 'at ' + s3(r) + ' s' }); K.busy = ''; ask(); }
    if (b.dataset.cpx) { K.pairs.splice(+b.dataset.cpx, 1); K.busy = ''; ask(); } if (b.dataset.cpm) { K.marks.splice(+b.dataset.cpm, 1); ask(); }
    if (id === 'cpAdd') { const n = q('#cpN').value.trim(); if (!n) return msg('Enter what the camera sees.'); if (at(K.now) === 0) return msg('An event in the first frame has no known time. Step to a later one.'); K.marks.push({ clip: K.now, name: n }); K.busy = ''; ask(); }
    if (id === 'cpPut') { const m = TM.td.map.markers; K.d.marks.forEach(x => { const t = +x.t.toFixed(4); if (!m.some(y => y.t === t && y.name === x.name)) m.push({ t, name: x.name }); }); K.marks = []; ask(); TM.tdRead(); }
  });
})(CAE);
