// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: a solved 2-D field (finite elements or CFD) as a contour plot. C.fieldPlot(host, o) draws it and gives { set(o), fit(), toCanvas(w, h, k), end() }.
     x, y        node positions in mm             tri or quads   node numbers, three or four to a cell (or grid: [nx, ny] for nodes stored row by row)
     v           value at each node, null where there is none (grey)          lo, hi   ends of the colour scale, else those of v
     name, unit, dec, disp     words of the scale (name [unit]), decimals, and a linear change from v to the shown unit
     map         'heat' (temperature) or 'field' (all else), which turn to the rainbow when Spectrum is set to it, 'grey',
                 'diverging' or 'app'            bands  number of colours, else the app's   above, below   colours past hi and lo
     yDown, mirror 'x' or 'y' (the other half across x = 0 or y = 0), view [x0, x1, y0, y1] in mm, h  height in px
     round       false keeps the scale at the ends of v. Otherwise, and without lo and hi, it runs to round values
     lines (true: contour lines at the ticks of the scale), mesh (cell edges, 'half' for the mirrored half only, in the colour meshC), marks (highest and lowest value), outline, axes     each true or false
     ghost { x, y }    the same mesh before it moved, drawn as a dashed outline
     spots [{ x, y, r }]   red rings round places of interest        frame   a red frame, for the close-up of such a place
     over [{ pts [[x, y], ...], c, w, dash, close, fill, label, at [x, y] }]      lines and words on top, in mm
   The colours come from a value interpolated at every pixel, so a band ends where the field does and not at a cell. One hidden WebGL canvas serves every plot. */
(function (C) {
  const { H, cv, A } = C, VS = '#version 300 es\nin vec2 aP;in float aV;in float aN;uniform vec4 uM;uniform vec4 uS;out float vV;out float vN;void main(){vV=aV;vN=aN;gl_Position=vec4((aP*uM.xy+uM.zw)*uS.xy+uS.zw,0.0,1.0);}';
  const FS = '#version 300 es\nprecision highp float;precision highp int;in float vV;in float vN;uniform sampler2D uLut;uniform float uNB;uniform vec3 uTick;uniform vec4 uAbove;uniform vec4 uBelow;uniform vec4 uNone;uniform vec4 uEdge;out vec4 o;'
    + 'vec3 pal(float i){return texelFetch(uLut,ivec2(int(clamp(i,0.0,uNB-1.0)),0),0).rgb;}'
    + 'void main(){if(uEdge.a>0.0){o=vec4(uEdge.rgb*uEdge.a,uEdge.a);return;}float s=vV*uNB,w=max(fwidth(s),1e-6),q=(vV-uTick.x)/uTick.y,g=max(fwidth(q),1e-6);if(vN>0.004){o=uNone;return;}'
    + 'float b=floor(s),f=s-b;vec3 c=w<1.0?mix(mix(pal(b-1.0),pal(b),clamp(f/w+0.5,0.0,1.0)),pal(b+1.0),clamp((f-1.0)/w+0.5,0.0,1.0)):mix(pal(s-1.0),pal(s),f);'
    + 'if(vV>1.0005&&uAbove.a>0.5)c=uAbove.rgb;if(vV<-0.0005&&uBelow.a>0.5)c=uBelow.rgb;'
    + 'float d=abs(fract(q+0.5)-0.5)/g;c*=1.0-0.38*uTick.z*(1.0-smoothstep(0.2,1.0,d/uNone.a))*(1.0-smoothstep(0.15,0.35,g));o=vec4(c,1.0);}';
  const MAPS = { heat: ['#000004', '#0c0826', '#240c4f', '#420a68', '#5d126e', '#781c6d', '#932667', '#ae305c', '#c73e4c', '#dd513a', '#ed6925', '#f8850f', '#fca50a', '#fac62d', '#f2e661', '#fcffa4'],
    field: ['#440154', '#481a6c', '#472f7d', '#414487', '#39568c', '#31688e', '#2a788e', '#23888e', '#1f988b', '#22a884', '#35b779', '#54c568', '#7ad151', '#a5db36', '#d2e21b', '#fde725'],
    grey: ['#101010', '#f4f4f4'], diverging: ['#2b4f9e', '#7fa6d8', '#f2f2ee', '#e59a78', '#a32035'] }, rgb = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16) / 255);
  /* the colours of a solved field: inferno for a temperature and viridis for the rest, or the rainbow when Spectrum is set to it */
  C.fieldPal = (map, n) => C.palN(n || C.NB(), map === 'app' || (A.cmap === 'rainbow' && (map === 'heat' || map === 'field')) ? null : MAPS[map]);
  /* the ends of a scale moved out to round values */
  C.roundEnds = (lo, hi) => { const t = hi > lo ? niceTicks(lo, hi, 12) : []; if (t.length < 2) return [lo, hi]; const s = t[1] - t[0]; return [Math.floor(lo / s + 1e-9) * s, Math.ceil(hi / s - 1e-9) * s]; };
  const clampN = (v, a, b) => Math.max(a, Math.min(b, v)), plots = new Set(); let G = null;
  const start = () => {
    if (G) return G.gl ? G : null; const c = document.createElement('canvas'), gl = c.getContext && c.getContext('webgl2', { antialias: true, premultipliedAlpha: true }); if (!gl) { G = {}; return null; }
    const P = gl.createProgram(); [[gl.VERTEX_SHADER, VS], [gl.FRAGMENT_SHADER, FS]].forEach(([t, s]) => { const h = gl.createShader(t); gl.shaderSource(h, s); gl.compileShader(h); if (!gl.getShaderParameter(h, gl.COMPILE_STATUS) && !gl.isContextLost()) throw new Error(gl.getShaderInfoLog(h)); gl.attachShader(P, h); });
    ['aP', 'aV', 'aN'].forEach((n, i) => gl.bindAttribLocation(P, i, n)); gl.linkProgram(P); const u = {}; ['uM', 'uS', 'uLut', 'uNB', 'uTick', 'uAbove', 'uBelow', 'uNone', 'uEdge'].forEach(n => { u[n] = gl.getUniformLocation(P, n); });
    c.addEventListener('webglcontextlost', () => { G = null; plots.forEach(p => { p.b = null; }); setTimeout(() => plots.forEach(p => p.draw()), 300); });
    return (G = { c, gl, P, u, lut: gl.createTexture(), max: gl.getParameter(gl.MAX_RENDERBUFFER_SIZE) });
  };
  /* every cell edge once as [a, b, a, b, ...], and the edges that belong to one cell only */
  const edgesOf = (cells, k, N) => {
    const n = cells.length / k, K = new Float64Array(cells.length); for (let i = 0; i < n; i++) for (let j = 0; j < k; j++) { const a = cells[i * k + j], b = cells[i * k + (j + 1) % k]; K[i * k + j] = a < b ? a * N + b : b * N + a; } K.sort();
    const all = [], rim = []; for (let i = 0; i < K.length;) { let j = i + 1; while (j < K.length && K[j] === K[i]) j++; const a = Math.floor(K[i] / N), b = K[i] - a * N; all.push(a, b); if (j - i === 1) rim.push(a, b); i = j; } return { all: new Uint32Array(all), rim };
  };
  /* the same edges joined into lines, so that a dash runs on round a corner */
  const chains = (rim, skip) => {
    const at = new Map(), put = (a, b) => { if (!at.has(a)) at.set(a, []); at.get(a).push(b); }, out = []; for (let i = 0; i < rim.length; i += 2) if (!skip(rim[i], rim[i + 1])) { put(rim[i], rim[i + 1]); put(rim[i + 1], rim[i]); }
    const walk = a => { const l = [a]; for (let b; at.get(a) && (b = at.get(a).pop()) != null;) { const r = at.get(b); r.splice(r.indexOf(a), 1); l.push(b); a = b; } if (l.length > 1) out.push(l); };
    [...at.keys()].filter(a => at.get(a).length === 1).forEach(walk); [...at.keys()].forEach(a => { while (at.get(a).length) walk(a); }); return out;
  };

  class Plot {
    constructor(host, o) {
      this.host = host; host.classList.add('fplot'); host.innerHTML = '<canvas role="img"></canvas><div class="fp-tip" hidden></div>'; this.c = host.firstChild; this.tip = host.lastChild; this.z = null; this.o = {}; const c = this.c; let last = null;
      const at = e => { const r = c.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; };
      c.addEventListener('pointerdown', e => { if (e.pointerType === 'touch' && !this.z) return; last = at(e); c.setPointerCapture(e.pointerId); });
      c.addEventListener('pointermove', e => { const p = at(e); if (last) { const t = this.T; this.z = { s: t.s, cx: t.cx - (p[0] - last[0]) / t.s, cy: t.cy + t.up * (p[1] - last[1]) / t.s }; last = p; this.tip.hidden = true; this.later(); } else this.read(p); });
      ['pointerup', 'pointercancel'].forEach(n => c.addEventListener(n, () => { last = null; })); c.addEventListener('pointerleave', () => { this.tip.hidden = true; });
      c.addEventListener('wheel', e => { if (!C.wheelZooms(c, e) || !this.T) return; e.preventDefault(); const t = this.T, p = at(e), k = Math.exp(-e.deltaY * 0.0015), s = clampN(t.s * k, this.s0 * 0.5, this.s0 * 200), m = t.inv(p), f = 1 - t.s / s; this.z = { s, cx: t.cx + (m[0] - t.cx) * f, cy: t.cy + (m[1] - t.cy) * f }; this.later(); }, { passive: false });
      c.addEventListener('dblclick', () => this.fit()); this.ro = new ResizeObserver(() => this.later()); this.ro.observe(host); plots.add(this); this.set(o);
    }
    later() { if (!this.raf) this.raf = requestAnimationFrame(() => { this.raf = 0; this.draw(); }); }
    fit() { this.z = null; this.draw(); }
    end() { this.free(); this.ro.disconnect(); plots.delete(this); }
    free() { if (this.b && G && G.gl) { Object.values(this.b).forEach(x => x instanceof WebGLBuffer && G.gl.deleteBuffer(x)); } this.b = null; }
    set(o) {
      const was = this.o, n = this.o = Object.assign({}, was, o), moved = ['x', 'y', 'tri', 'quads', 'grid', 'mirror'].some(k => n[k] !== was[k]);
      if (moved) {
        this.free(); this.bk = null; const N = n.x.length; let q = n.quads, k = 4;
        if (n.grid) { const [nx, ny] = n.grid; q = new Uint32Array((nx - 1) * (ny - 1) * 4); let m = 0; for (let j = 0; j < ny - 1; j++) for (let i = 0; i < nx - 1; i++) { const a = j * nx + i; q.set([a, a + 1, a + nx + 1, a + nx], m); m += 4; } }
        else { if (!q) { q = n.tri; k = 3; } q = q.length && q[0].length ? Uint32Array.from(q.flat()) : q; }
        this.cells = q; this.k = k; if (k === 3) this.t = Uint32Array.from(q); else { const t = this.t = new Uint32Array(q.length / 4 * 6); for (let i = 0, m = 0; i < q.length; i += 4, m += 6) t.set([q[i], q[i + 1], q[i + 2], q[i], q[i + 2], q[i + 3]], m); }
        this.E = n.outline === false && !n.mesh ? null : edgesOf(q, k, N); let a = [Infinity, -Infinity, Infinity, -Infinity]; for (let i = 0; i < N; i++) { const x = n.x[i], y = n.y[i]; if (x < a[0]) a[0] = x; if (x > a[1]) a[1] = x; if (y < a[2]) a[2] = y; if (y > a[3]) a[3] = y; }
        if (n.mirror === 'x') { const m = Math.max(-a[0], a[1]); a[0] = -m; a[1] = m; } if (n.mirror === 'y') { const m = Math.max(-a[2], a[3]); a[2] = -m; a[3] = m; } this.box = a;
        this.copies = n.mirror === 'x' ? [[1, 1], [-1, 1]] : n.mirror === 'y' ? [[1, 1], [1, -1]] : [[1, 1]];
      } else if (!this.E && (n.mesh || n.outline !== false)) this.E = edgesOf(this.cells, this.k, n.x.length);
      if (moved || n.v !== was.v) { let lo = Infinity, hi = -Infinity, a = -1, b = -1; n.v.forEach((v, i) => { if (v == null || v !== v) return; if (v < lo) { lo = v; a = i; } if (v > hi) { hi = v; b = i; } }); this.ends = { lo, hi, a, b }; }
      if (n.v !== was.v || n.lo !== was.lo || n.hi !== was.hi) this.newV = true;
      const e = this.ends, f = n.disp || (v => v), c0 = f(0), c1 = f(1) - c0, [rl, rh] = n.round === false ? [e.lo, e.hi] : C.roundEnds(f(e.lo), f(e.hi)).map(d => (n.round === false ? d : (d - c0) / c1)), lo = this.lo, hi = this.hi; this.lo = n.lo == null ? rl : n.lo; this.hi = n.hi == null ? rh : n.hi; if (!(this.hi > this.lo)) this.hi = this.lo + 1; if (lo !== this.lo || hi !== this.hi) this.newV = true;
      const dl = f(this.lo), dh = f(this.hi); this.ticks = niceTicks(Math.min(dl, dh), Math.max(dl, dh), 8).map(d => ({ d, t: ((d - c0) / c1 - this.lo) / (this.hi - this.lo) })).filter(k => k.t >= -1e-9 && k.t <= 1 + 1e-9);
      this.dec = n.dec != null ? n.dec : this.ticks.length > 1 ? clampN(Math.ceil(-Math.log10(Math.abs(this.ticks[1].d - this.ticks[0].d)) - 1e-9), 0, 4) : 0;
      if (n.aria) this.c.setAttribute('aria-label', n.aria); if (n.view !== was.view) this.z = null; this.draw();
    }
    pal() { const o = this.o; return C.fieldPal(o.map || 'field', o.bands); }
    txt(v, d) { const f = this.o.disp || (x => x); return fmt(f(v), d == null ? this.dec : d); }
    /* the field alone on the shared canvas, W by Hh device pixels for the box of the plot */
    field(T, W, Hh, k) {
      const g = start(); if (!g) return null; const { c, gl, u } = g, o = this.o; if (c.width < W || c.height < Hh) { c.width = Math.max(c.width, W); c.height = Math.max(c.height, Hh); }
      const buf = (t, d, old) => { const b = old || gl.createBuffer(); gl.bindBuffer(t, b); gl.bufferData(t, d, gl.STATIC_DRAW); return b; }, N = o.x.length;
      if (!this.b) { const p = new Float32Array(2 * N); for (let i = 0; i < N; i++) { p[2 * i] = o.x[i]; p[2 * i + 1] = o.y[i]; } this.b = { p: buf(gl.ARRAY_BUFFER, p), i: buf(gl.ELEMENT_ARRAY_BUFFER, this.t) }; this.newV = true; }
      if (this.newV) { const a = new Float32Array(2 * N), w = this.hi - this.lo; for (let i = 0; i < N; i++) { const v = o.v[i], no = v == null || v !== v; a[2 * i] = no ? 0 : (v - this.lo) / w; a[2 * i + 1] = no ? 1 : 0; } this.b.v = buf(gl.ARRAY_BUFFER, a, this.b.v); this.newV = false; }
      const pal = this.pal(), lut = new Uint8Array(pal.length * 4); pal.forEach((h, i) => lut.set([...rgb(h).map(x => Math.round(x * 255)), 255], 4 * i)); gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, g.lut); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, pal.length, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE, lut);
      [[gl.TEXTURE_MIN_FILTER, gl.NEAREST], [gl.TEXTURE_MAG_FILTER, gl.NEAREST], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]].forEach(a => gl.texParameteri(gl.TEXTURE_2D, a[0], a[1]));
      gl.viewport(0, c.height - Hh, W, Hh); gl.disable(gl.DEPTH_TEST); gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA); gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT); gl.useProgram(g.P);
      const col = (n, h) => gl.uniform4f(u[n], ...(h ? rgb(h) : [0, 0, 0]), h ? 1 : 0), tk = this.ticks, st = tk.length > 1 ? Math.abs(tk[1].t - tk[0].t) : 0, sx = 2 * T.s / (W / k), sy = 2 * T.s * T.up / (Hh / k);
      gl.uniform1i(u.uLut, 0); gl.uniform1f(u.uNB, pal.length); gl.uniform3f(u.uTick, st ? tk[0].t : 0, st || 1, !o.lines || !st ? 0 : 1); col('uAbove', o.above); col('uBelow', o.below); gl.uniform4f(u.uNone, 0.72, 0.73, 0.75, Math.max(1, k * 0.8)); gl.uniform4f(u.uEdge, 0, 0, 0, 0); gl.uniform4f(u.uS, sx, sy, -T.cx * sx, -T.cy * sy);
      const at = (i, b, n, s, f) => { gl.bindBuffer(gl.ARRAY_BUFFER, b); gl.enableVertexAttribArray(i); gl.vertexAttribPointer(i, n, gl.FLOAT, false, s, f); }; at(0, this.b.p, 2, 0, 0); at(1, this.b.v, 1, 8, 0); at(2, this.b.v, 1, 8, 4);
      gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, this.b.i); this.copies.forEach(m => { gl.uniform4f(u.uM, m[0], m[1], 0, 0); gl.drawElements(gl.TRIANGLES, this.t.length, gl.UNSIGNED_INT, 0); });
      if (o.mesh && this.E) { if (!this.b.e) this.b.e = buf(gl.ELEMENT_ARRAY_BUFFER, this.E.all); gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, this.b.e); gl.uniform4f(u.uEdge, ...rgb(o.meshC || '#000000'), Math.min(0.5, 0.16 + 0.14 * k)); this.copies.slice(o.mesh === 'half' ? -1 : 0).forEach(m => { gl.uniform4f(u.uM, m[0], m[1], 0, 0); gl.drawElements(gl.LINES, this.E.all.length, gl.UNSIGNED_INT, 0); }); }
      return c;
    }
    draw() {
      for (const p of plots) if (p !== this && p.b && !p.c.isConnected) p.free();      // a page that was left keeps no buffers
      const w = this.host.clientWidth; if (!w || !this.c.isConnected || !this.t) return; const h = this.o.h || Math.round(w * 0.75), k = Math.min(3, window.devicePixelRatio || 1);
      if (this.c.width !== Math.round(w * k) || this.c.height !== Math.round(h * k)) { this.c.width = Math.round(w * k); this.c.height = Math.round(h * k); this.c.style.height = h + 'px'; } this.T = this.paint(this.c, w, h, k);
    }
    /* the whole plot on a new canvas of w by h CSS pixels at k device pixels each, for a picture or one frame of a video */
    toCanvas(w, h, k) { const c = document.createElement('canvas'); c.width = Math.round(w * (k || 1)); c.height = Math.round(h * (k || 1)); this.paint(c, w, h, k || 1, true); return c; }
    paint(c, w, h, k, file) {
      const o = this.o, g = c.getContext('2d'), ax = o.axes !== false, L = ax ? 52 : 4, R = o.scale === false ? 8 : 96, Tp = 10, B = ax ? 36 : 4, pw = Math.max(20, w - L - R), ph = Math.max(20, h - Tp - B), v = o.view || this.box, pad = o.view ? 1 : 1.05;
      const s0 = Math.min(pw / ((v[1] - v[0]) * pad || 1), ph / ((v[3] - v[2]) * pad || 1)), up = o.yDown ? -1 : 1; if (!file) this.s0 = s0; const z = this.z, s = z ? z.s * (s0 / this.s0) : s0, cx = z ? z.cx : (v[0] + v[1]) / 2, cy = z ? z.cy : (v[2] + v[3]) / 2;
      const X = x => L + pw / 2 + (x - cx) * s, Y = y => Tp + ph / 2 - up * (y - cy) * s, T = { s, cx, cy, up, inv: p => [cx + (p[0] - L - pw / 2) / s, cy - up * (p[1] - Tp - ph / 2) / s], in: p => p[0] >= L && p[0] <= L + pw && p[1] >= Tp && p[1] <= Tp + ph }, ink = cv('--ink'), ink2 = cv('--ink2'), fam = getComputedStyle(this.host).fontFamily || 'sans-serif';
      g.setTransform(k, 0, 0, k, 0, 0); g.clearRect(0, 0, w, h); if (file) { g.fillStyle = '#fff'; g.fillRect(0, 0, w, h); } g.lineJoin = 'round'; const font = (px, b) => { g.font = (b ? '600 ' : '') + px + 'px ' + fam; }, say = (t, x, y, a, c_, halo) => { g.textAlign = a || 'left'; if (halo) { g.lineWidth = 3; g.strokeStyle = halo; g.strokeText(t, x, y); } g.fillStyle = c_ || ink2; g.fillText(t, x, y); };
      g.save(); g.beginPath(); g.rect(L, Tp, pw, ph); g.clip(); g.fillStyle = o.back || '#fff'; g.fillRect(L, Tp, pw, ph);
      const W = Math.round(pw * k), Hh = Math.round(ph * k), F = this.field(T, W, Hh, k); if (F) { g.save(); g.setTransform(1, 0, 0, 1, 0, 0); g.drawImage(F, 0, 0, W, Hh, Math.round(L * k), Math.round(Tp * k), W, Hh); g.restore(); } else this.plain(g, X, Y);
      const line = (pts, close) => { g.beginPath(); pts.forEach((p, i) => g[i ? 'lineTo' : 'moveTo'](X(p[0]), Y(p[1]))); if (close) g.closePath(); }, rim = (x, y) => this.rims().forEach(l => this.copies.forEach(m => { line(l.map(i => [x[i] * m[0], y[i] * m[1]])); g.stroke(); }));
      (o.under || []).forEach(l => { line(l.pts, true); g.fillStyle = l.fill; g.fill(); }); if (o.ghost) { g.strokeStyle = ink2; g.lineWidth = 1; g.setLineDash([5, 4]); rim(o.ghost.x, o.ghost.y); g.setLineDash([]); } if (o.outline !== false && this.E) { g.strokeStyle = ink; g.lineWidth = 1.2; rim(o.x, o.y); }
      (o.spots || []).forEach(p => { g.beginPath(); g.arc(X(p.x), Y(p.y), p.r * s, 0, 7); g.strokeStyle = '#fff'; g.lineWidth = 4.5; g.stroke(); g.strokeStyle = '#d3232a'; g.lineWidth = 2.5; g.stroke(); });
      font(12); (o.over || []).forEach(l => { if (l.pts) { line(l.pts, l.close); if (l.fill) { g.fillStyle = l.fill; g.fill(); } if (l.w !== 0) { g.strokeStyle = l.c || ink; g.lineWidth = l.w || 1.2; g.setLineDash(l.dash || []); g.stroke(); g.setLineDash([]); } } if (l.label) { const p = l.at || l.pts[l.pts.length - 1]; font(l.px || 12, l.bold); say(l.label, X(p[0]), Y(p[1]) + 4, l.align || 'center', l.c || ink, l.halo === false ? null : 'rgba(255,255,255,.85)'); } });
      g.restore(); if (o.marks !== false && this.ends.b >= 0) [[this.ends.b, 'Max '], [this.ends.a, 'Min ']].forEach(([i, t]) => {
        const x = X(o.x[i]), y = Y(o.y[i]), side = x > L + pw * 0.62 ? -1 : 1, yy = y + 17 > Tp + ph - 8 ? y - 13 : Math.max(y, Tp) + 13; if (x < L - 1 || x > L + pw + 1 || y < Tp - 1 || y > Tp + ph + 1) return; g.beginPath(); g.arc(x, y, 4, 0, 7); g.fillStyle = '#fff'; g.fill(); g.strokeStyle = '#111'; g.lineWidth = 1.6; g.stroke(); font(12, 1);
        const s_ = t + this.txt(i === this.ends.b ? this.ends.hi : this.ends.lo), tw = g.measureText(s_).width, left = side > 0 ? x + 9 : x - 9 - tw, mid = clampN(x - tw / 2, Math.max(L, X(this.box[0])) + 3, Math.min(L + pw, X(this.box[1])) - tw - 3), free = (a, b) => b > Tp + 8 && b < Tp + ph - 6 && [0, 0.25, 0.5, 0.75, 1].every(f => this.value(...T.inv([a + f * tw, b])) !== undefined);
        const [a, b] = this.t.length > 90000 ? [left, yy] : [[left, yy], [mid, y + 17], [mid, y - 17]].find(p => free(...p)) || [left, yy]; say(s_, a, b + 4, 'left', '#111', 'rgba(255,255,255,.9)'); });
      if (o.frame) { g.strokeStyle = '#d3232a'; g.lineWidth = 2.5; g.strokeRect(L, Tp, pw, ph); } else if (ax) { g.beginPath(); g.moveTo(L - 0.5, Tp); g.lineTo(L - 0.5, Tp + ph + 0.5); g.lineTo(L + pw, Tp + ph + 0.5); g.stroke(); }
      g.strokeStyle = ink2; g.lineWidth = 1; if (ax) {
        const f = KIND.Lmm.to, d = m => f(m * 1e-3), un = ku('Lmm'), a = T.inv([L, Tp + ph]), b = T.inv([L + pw, Tp]), one = d(1), tick = (p, q_, n) => { const l = niceTicks(Math.min(p, q_) * one, Math.max(p, q_) * one, n), e = l.length > 1 ? clampN(Math.ceil(-Math.log10(l[1] - l[0]) - 1e-9), 0, 4) : 1; return l.map(t => [t / one, fmt(+t.toFixed(e) || 0, e)]); }; font(11.5); g.beginPath();
        tick(a[0], b[0], clampN(Math.round(pw / 55), 3, 8)).forEach(([x, t]) => { const p = X(x); if (p < L - 1 || p > L + pw + 1) return; g.moveTo(p, Tp + ph); g.lineTo(p, Tp + ph + 4); say(t, p, Tp + ph + 16, 'center'); }); tick(a[1], b[1], clampN(Math.round(ph / 46), 2, 9)).forEach(([y, t]) => { const p = Y(y); if (p < Tp - 1 || p > Tp + ph + 1) return; g.moveTo(L - 4, p); g.lineTo(L, p); say(t, L - 7, p + 4, 'right'); }); g.stroke();
        say((o.xname ? o.xname + ' ' : '') + '[' + un + ']', L + pw / 2, h - 5, 'center'); g.save(); g.translate(11, Tp + ph / 2); g.rotate(-Math.PI / 2); say((o.yname ? o.yname + ' ' : '') + '[' + un + ']', 0, 0, 'center'); g.restore();
      }
      if (o.scale !== false) {
        const pal = this.pal(), x = L + pw + 14, y0 = Tp, bh = ph, n = pal.length, yt = t => y0 + bh * (1 - t); pal.forEach((p, i) => { const a = Math.round(yt((i + 1) / n) * k) / k, b = Math.round(yt(i / n) * k) / k; g.fillStyle = p; g.fillRect(x, a, 16, b - a); });
        g.strokeStyle = ink2; g.strokeRect(x - 0.5, y0 - 0.5, 17, bh + 1); font(11.5); g.beginPath(); const ends = [[1, this.hi, o.above ? '≥ ' : ''], [0, this.lo, o.below ? '≤ ' : '']]; this.ticks.forEach(t => { const y = yt(t.t); g.moveTo(x + 11, y); g.lineTo(x + 20, y); if (ends.every(e => Math.abs(yt(e[0]) - y) > 17)) say(fmt(t.d, this.dec), x + 23, y + 4); }); g.stroke(); font(11.5, 1); ends.forEach(e => say(e[2] + this.txt(e[1]), x + 23, yt(e[0]) + (e[0] ? 8 : 0), 'left', ink)); font(12); g.save(); g.translate(w - 5, Tp + ph / 2); g.rotate(-Math.PI / 2); say((o.name || '') + (o.unit ? ' [' + o.unit + ']' : ''), 0, 0, 'center', ink); g.restore();
      }
      return T;
    }
    rims() { if (!this.E) return []; const o = this.o, m = o.mirror, p = (o.ghost || o)[m || 'x'], e = 1e-6 * (this.box[1] - this.box[0]), r = this.E.rim; return r.chains && r.m === m ? r.chains : (r.m = m, r.chains = chains(r, (a, b) => m && Math.abs(p[a]) < e && Math.abs(p[b]) < e)); }
    /* without WebGL: one colour to a triangle */
    plain(g, X, Y) { const o = this.o, t = this.t, pal = this.pal(), n = pal.length; for (const m of this.copies) for (let i = 0; i < t.length; i += 3) { const a = [t[i], t[i + 1], t[i + 2]], none = a.some(j => o.v[j] == null), v = a.reduce((s, j) => s + o.v[j], 0) / 3; g.fillStyle = g.strokeStyle = none ? '#b8babf' : pal[clampN(Math.floor((v - this.lo) / (this.hi - this.lo) * n), 0, n - 1)]; g.lineWidth = 0.5; g.beginPath(); a.forEach((j, q) => g[q ? 'lineTo' : 'moveTo'](X(o.x[j] * m[0]), Y(o.y[j] * m[1]))); g.closePath(); g.fill(); g.stroke(); } }
    /* value at a place in mm, or undefined outside the mesh */
    value(x, y) {
      const o = this.o, t = this.t, [x0, x1, y0, y1] = this.box, n = clampN(Math.round(Math.sqrt(t.length / 6)), 4, 400), ix = v => clampN(Math.floor((v - x0) / (x1 - x0) * n), 0, n - 1), iy = v => clampN(Math.floor((v - y0) / (y1 - y0) * n), 0, n - 1);
      if (!this.bk) { const b = this.bk = Array.from({ length: n * n }, () => []); for (let i = 0; i < t.length; i += 3) { const a = [o.x[t[i]], o.x[t[i + 1]], o.x[t[i + 2]]], c = [o.y[t[i]], o.y[t[i + 1]], o.y[t[i + 2]]]; for (let p = ix(Math.min(...a)); p <= ix(Math.max(...a)); p++) for (let q = iy(Math.min(...c)); q <= iy(Math.max(...c)); q++) b[q * n + p].push(i); } }
      for (const m of this.copies) { const px = x * m[0], py = y * m[1]; for (const i of this.bk[iy(py) * n + ix(px)]) { const [a, b, c] = [t[i], t[i + 1], t[i + 2]], ax = o.x[a], ay = o.y[a], ux = o.x[b] - ax, uy = o.y[b] - ay, wx = o.x[c] - ax, wy = o.y[c] - ay, d = ux * wy - uy * wx, r = ((px - ax) * wy - (py - ay) * wx) / d, s = (ux * (py - ay) - uy * (px - ax)) / d; if (r >= -1e-6 && s >= -1e-6 && r + s <= 1 + 1e-6) return [a, b, c].some(j => o.v[j] == null) ? null : o.v[a] * (1 - r - s) + o.v[b] * r + o.v[c] * s; } }
    }
    read(p) {
      const T = this.T, tip = this.tip; if (!T || !T.in(p)) { tip.hidden = true; return; } const m = T.inv(p), v = this.value(...m); if (v === undefined) { tip.hidden = true; return; } const d = x => kd('Lmm', x * 1e-3, 2);
      tip.innerHTML = '<b>' + (v === null ? 'NOT CHECKED' : this.txt(v, Math.max(this.dec, Math.abs(this.hi - this.lo) < 10 ? 2 : 0)) + ' ' + H(this.o.unit || '')) + '</b><br>' + d(m[0]) + ', ' + d(m[1]) + ' ' + ku('Lmm'); tip.hidden = false; const w = this.host.clientWidth; tip.style.left = (p[0] + 14 + tip.offsetWidth > w ? p[0] - 10 - tip.offsetWidth : p[0] + 14) + 'px'; tip.style.top = Math.max(0, p[1] - 34) + 'px';
    }
  }
  /* a host that already holds a plot takes the new values and keeps its zoom */
  C.fieldPlot = (host, o) => { const p = host._plot; if (p && p.c.parentNode === host) { p.set(o); return p; } if (p) p.end(); return (host._plot = new Plot(host, o)); };
})(CAE);
