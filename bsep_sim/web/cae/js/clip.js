// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: a short video that plays in a page, beside the picture it belongs to.
     C.clip(host, o)    call it again after every change, with the same id it only brings the words up to date
   o: { id, title, status (shown as it is, say UNVALIDATED), note, frames (a number, or a function of the data), fps, aspect, aria,
        load()          -> data or a promise of it, called once, when Play is pressed
        ready           true: the data is at hand, so the first frame is drawn at once. Else poster (a picture) stands there until Play
        paint(cv, d, i) draws frame i on the canvas
        says(d, i)      -> words beside the slider, such as the time
        scale(d)        -> { name, unit, lo, hi, colours: [css, ...] }
        stale(d)        -> why the video is not of the open design, or ''. d is null before it is loaded
        more            HTML after the note }
   It plays when asked to and never by itself. It stops when it is out of sight, when the page is hidden and when its page is left. */
(function (C) {
  const { H, GL } = C, all = new Map();
  const seen = typeof IntersectionObserver === 'function' ? new IntersectionObserver(es => es.forEach(e => { const k = all.get(e.target._clip); if (k && k.host === e.target) { k.seen = e.isIntersecting; if (k.seen) k.first(); else k.play(false); } })) : null;
  class Clip {
    constructor(id) { this.id = id; this.i = 0; this.d = null; this.seen = !seen; this.on = false; }
    get n() { const f = this.o.frames; return typeof f === 'function' ? f(this.d) : f; }
    $(s) { return this.host.querySelector(s); }
    mount(host) {
      if (this.host && this.host !== host && seen) seen.unobserve(this.host); this.play(false); this.host = host; host._clip = this.id; const o = this.o;
      host.innerHTML = '<figure class="clip"><figcaption><b>' + H(o.title) + '</b> <span class="clst"></span></figcaption><div class="clold"></div><div class="clbox" style="aspect-ratio:' + (o.aspect || 16 / 9) + '"><canvas role="img" aria-label="' + H(o.aria || o.title) + '"></canvas>'
        + (o.poster ? '<img src="' + H(o.poster) + '" alt="" loading="lazy">' : '') + '<button class="clbig" aria-label="Play ' + H(o.title) + '"><span></span></button></div>'
        + '<div class="clbar"><button class="bt sm clgo">Play</button><input type="range" min="0" max="' + (this.n - 1) + '" value="' + this.i + '" aria-label="Frame"><span class="clsay"></span></div><div class="clkey"></div><div class="hint clnote"></div></figure>';
      this.$('.clbox').onclick = this.$('.clgo').onclick = () => this.ask(!this.on);
      this.$('input').oninput = async e => { const i = +e.target.value; this.play(false); if (await this.get()) { this.i = i; this.draw(); } };
      this.words(); if (seen) seen.observe(host); else this.first();
    }
    words() {
      const o = this.o, put = (s, h) => { const e = this.$(s); if (e._h !== h) e.innerHTML = e._h = h; }, old = o.stale ? o.stale(this.d) : '', k = this.d && o.scale ? o.scale(this.d) : null, f = v => String(+v.toPrecision(3));
      put('.clst', o.status ? H(o.status) : ''); put('.clold', this.err ? '<div class="banner bad">' + GL.fail + '<span>The video did not load: ' + H(this.err) + '</span></div>' : old ? '<div class="banner stl">' + GL.stale + '<span>' + H(old) + '</span></div>' : ''); put('.clnote', (o.note || '') + (o.more ? ' ' + o.more : ''));
      put('.clkey', k ? '<span>' + H(k.name + (k.unit ? ' [' + k.unit + ']' : '')) + '</span><u>' + f(k.lo) + '</u><i style="background:linear-gradient(90deg,' + k.colours.join(',') + ')"></i><u>' + f(k.hi) + '</u>' : ''); this.host.firstChild.classList.toggle('clof', !!old);
    }
    /* the first frame without being asked, only when that costs no download */
    async first() { if (this.o.ready && !this.d) await this.get(); if (this.d) this.draw(); }
    async get() {
      if (this.d) return this.d; const host = this.host; if (!this.wait) { this.$('.clsay').textContent = 'Loading'; this.err = ''; this.wait = Promise.resolve().then(() => this.o.load()); }
      try { this.d = await this.wait; } catch (e) { this.err = e.message; } this.wait = null; if (this.host === host && host.isConnected) { this.$('.clsay').textContent = ''; this.words(); } return this.d;
    }
    async ask(v) { if (!v) return this.play(false); this.want = true; const d = await this.get(); if (d && this.want && this.host.isConnected && this.seen && !document.hidden) this.play(true); }
    play(v) {
      if (!v) this.want = false; if (v === this.on) return; this.on = v; cancelAnimationFrame(this.raf); const b = this.host && this.$('.clgo'); if (b) { b.textContent = v ? 'Pause' : 'Play'; this.host.firstChild.classList.toggle('clon', v); } if (!v) return;
      all.forEach(k => { if (k !== this) k.play(false); });      /* one at a time */
      let t0 = null, i0 = this.i; const step = t => {
        if (!this.on) return; if (!this.host.isConnected || document.hidden || !this.host.offsetParent) return this.play(false);
        if (t0 == null) t0 = t; const i = (i0 + Math.floor((t - t0) / 1000 * this.o.fps)) % this.n; if (i !== this.i || !this.drawn) { this.i = i; this.draw(); } this.raf = requestAnimationFrame(step);
      }; this.raf = requestAnimationFrame(step);
    }
    draw() {
      if (!this.d || !this.host.isConnected) return; const cv = this.$('canvas'), w = Math.min(1600, Math.round((cv.clientWidth || 800) * Math.min(2, window.devicePixelRatio || 1))), h = Math.round(w / (this.o.aspect || 16 / 9)); if (cv.width !== w || cv.height !== h) { cv.width = w; cv.height = h; }
      this.i = Math.min(this.i, this.n - 1); this.$('input').max = this.n - 1; this.o.paint(cv, this.d, this.i); this.drawn = true; this.host.firstChild.classList.add('clhas'); this.$('input').value = this.i; this.$('.clsay').textContent = this.o.says ? this.o.says(this.d, this.i) : '';
    }
  }
  C.clip = (host, o) => {
    if (!host) return null; let k = all.get(o.id); if (!k) all.set(o.id, k = new Clip(o.id)); const look = C.A.cmap + JSON.stringify(typeof U === 'undefined' ? 0 : U) + (o.key || ''), renew = k.o && k.look !== look; k.o = o; k.look = look;
    if (renew && o.key != null) { k.d = null; k.wait = null; }      /* another design behind the same clip */
    if (k.host !== host || !host.firstChild) k.mount(host); else { k.words(); if (renew && k.seen) k.first(); } return k;
  };
  document.addEventListener('visibilitychange', () => { if (document.hidden) all.forEach(k => k.play(false)); });
})(window.CAE);
