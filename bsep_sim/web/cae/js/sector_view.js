// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: 5.3 the solved 3-D sector of the wall as a picture (surface of the server task 'sector3d'), coloured by temperature or stress, and the names, ranges
   and legends of the stress fields, which the 2-D wall cell shares. The camera and the canvas are those of the CAD part viewer (cad.js). */
(function (C) {
  const { q, H } = C, S = { k: 'vm', view: null, n: 3, mesh: true }, NAMES = [['T', 'Temperature'], ['vm', 'von Mises'], ['hoop', 'Hoop'], ['axial', 'Axial'], ['use', 'Stress / yield']];
  const range = v => v.reduce((a, x) => (x == null ? a : [Math.min(a[0], x), Math.max(a[1], x)]), [Infinity, -Infinity]);
  const seg = (attr, on, all) => '<div class="seg" role="group" aria-label="Colour">' + NAMES.filter(n => all || n[0] !== 'T').map(n => '<button data-' + attr + '="' + n[0] + '" aria-pressed="' + (n[0] === on) + '" class="' + (n[0] === on ? 'on' : '') + '">' + n[1] + '</button>').join('') + '</div>';
  const none = v => (v.some(x => x == null) ? '<span class="hint" style="padding:0 6px">Grey: NOT CHECKED, outside the strength data</span>' : '');

  const VS = 'attribute vec3 aP;attribute vec3 aN;attribute float aV;uniform mat4 uMVP;uniform vec3 uTurn;varying vec3 vN;varying float vV;'
    + 'void main(){float c=uTurn.x,s=uTurn.y;vec3 p=vec3(aP.x,c*aP.y-s*(aP.z-uTurn.z),s*aP.y+c*(aP.z-uTurn.z)+uTurn.z);vN=vec3(aN.x,c*aN.y-s*aN.z,s*aN.y+c*aN.z);vV=aV;gl_Position=uMVP*vec4(p,1.0);}';
  const FS = 'precision highp float;varying vec3 vN;varying float vV;uniform sampler2D uLut;uniform float uNB;uniform vec4 uLine;uniform vec3 uNone;uniform vec3 uEye;uniform vec3 uUp;uniform vec3 uRight;'
    + 'void main(){if(uLine.a>0.0){gl_FragColor=vec4(uLine.rgb*uLine.a,uLine.a);return;}vec3 c=uNone;if(vV>-0.5)c=texture2D(uLut,vec2((floor(clamp(vV,0.0,0.9999)*uNB)+0.5)/uNB,0.5)).rgb;'
    + 'vec3 n=normalize(vN);if(dot(n,uEye)<0.0)n=-n;gl_FragColor=vec4(c*(0.78+0.24*max(dot(n,normalize(uEye+0.7*uUp-0.35*uRight)),0.0)),1.0);}';
  const rgb = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16)), HOME = [-0.62, 0.5], pal = k => C.fieldPal(k === 'T' ? 'heat' : 'field');
  /* the scale runs to round values of the unit on show */
  const ends = (k, v) => { const [a, b] = range(v), f = k === 'T' ? KIND.T.to : x => x, c = f(0), m = f(1) - c; return C.roundEnds(f(a), f(b)).map(d => (d - c) / m); };
  let View = null;
  const make = host => {
    View = View || class extends C.CadMesh {
      constructor(h) { super(h, 'Solved wall sector', [VS, FS, ['aP', 'aN', 'aV']]); [this.cam.yaw, this.cam.pitch] = HOME; if (this.gl) this.lut = this.gl.createTexture(); }
      /* a corner has one normal on each side of the sector: smooth round the wall and along it, sharp at the edges. count: channels side by side */
      set(s, count) {
        if (!this.gl || (this.s === s && this.count === count)) return; const gl = this.gl, B = (t, d) => this.G.buf(gl, t, d), np = s.p.length;
        if (this.s !== s) {
          this.free(); this.s = s; const at = new Map(), P = [], N = [], n = s.quads.length, I = new Uint32Array(n * 6); this.own = [];
          s.quads.forEach((f, i) => {
            const p = f.map(j => s.p[j]), a = p[2].map((v, k) => v - p[0][k]), b = p[3].map((v, k) => v - p[1][k]), m = [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
            const c = f.map((j, k) => { const key = s.side[i] * np + j; let q = at.get(key); if (q == null) { at.set(key, q = this.own.length); this.own.push(j); P.push(...p[k]); N.push(0, 0, 0); } const o = 3 * q, t = N[o] * m[0] + N[o + 1] * m[1] + N[o + 2] * m[2] < 0 ? -1 : 1; for (let l = 0; l < 3; l++) N[o + l] += t * m[l]; return q; }); I.set([c[0], c[1], c[2], c[0], c[2], c[3]], 6 * i);
          });
          this.b = { p: B(gl.ARRAY_BUFFER, new Float32Array(P)), n: B(gl.ARRAY_BUFFER, new Float32Array(N)), v: B(gl.ARRAY_BUFFER, new Float32Array(this.own.length)), i: B(gl.ELEMENT_ARRAY_BUFFER, I), lp: B(gl.ARRAY_BUFFER, new Float32Array(s.p.flat())), e: B(gl.ELEMENT_ARRAY_BUFFER, new Uint32Array(s.lines.flat())), r: B(gl.ELEMENT_ARRAY_BUFFER, new Uint32Array(s.rim.flat())) };
        }
        this.count = count; const h = (count - 1) / 2; this.turns = Array.from({ length: count }, (_, i) => [Math.cos((i - h) * s.angle), Math.sin((i - h) * s.angle), s.axis]); const lo = [Infinity, Infinity, Infinity], hi = [-Infinity, -Infinity, -Infinity];
        for (const [c, sn, z] of this.turns) for (const p of s.p) [p[0], c * p[1] - sn * (p[2] - z), sn * p[1] + c * (p[2] - z) + z].forEach((v, k) => { if (v < lo[k]) lo[k] = v; if (v > hi[k]) hi[k] = v; }); this.lo = lo; this.hi = hi; this.c = lo.map((v, i) => (v + hi[i]) / 2); this.R = Math.hypot(...lo.map((v, i) => hi[i] - v)) / 2;
      }
      /* the box of the sector as it is seen, so that it fills the picture */
      half() {
        const { yaw, pitch, z } = this.cam, cp = Math.cos(pitch), sp = Math.sin(pitch), rt = [-Math.sin(yaw), Math.cos(yaw), 0], up = [-sp * Math.cos(yaw), -sp * Math.sin(yaw), cp], d = this.lo.map((v, i) => (this.hi[i] - v) / 2), ext = a => a.reduce((t, v, i) => t + Math.abs(v) * d[i], 0), W = this.host.clientWidth || 1, Hh = this.host.clientHeight || 1; return 0.98 * Math.max(ext(up), ext(rt) * Hh / W) / z;
      }
      paint(k, mesh) {
        if (!this.b) return; const gl = this.gl, v = this.s[k], [lo, hi] = ends(k, v), w = hi - lo || 1, cols = pal(k), nb = cols.length, lut = new Uint8Array(nb * 4); cols.forEach((c, i) => lut.set([...rgb(c), 255], 4 * i)); this.nb = nb; this.mesh = mesh;
        gl.bindBuffer(gl.ARRAY_BUFFER, this.b.v); gl.bufferData(gl.ARRAY_BUFFER, Float32Array.from(this.own, j => (v[j] == null ? -9 : (v[j] - lo) / w)), gl.STATIC_DRAW); gl.bindTexture(gl.TEXTURE_2D, this.lut); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, nb, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE, lut);
        [[gl.TEXTURE_MIN_FILTER, gl.NEAREST], [gl.TEXTURE_MAG_FILTER, gl.NEAREST], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]].forEach(a => gl.texParameteri(gl.TEXTURE_2D, a[0], a[1])); this.draw();
      }
      draw() {
        const v3 = this.begin(); if (!v3) return; const { gl, u } = v3, b = this.b, at = (i, x, n) => { gl.bindBuffer(gl.ARRAY_BUFFER, x); gl.enableVertexAttribArray(i); gl.vertexAttribPointer(i, n, gl.FLOAT, false, 0, 0); }, each = f => this.turns.forEach(t => { gl.uniform3fv(u.uTurn, t); f(); });
        gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, this.lut); gl.uniform1i(u.uLut, 0); gl.uniform1f(u.uNB, this.nb); gl.uniform3f(u.uNone, 0.72, 0.73, 0.75); gl.uniform4f(u.uLine, 0, 0, 0, 0); at(0, b.p, 3); at(1, b.n, 3); at(2, b.v, 1);
        gl.enable(gl.POLYGON_OFFSET_FILL); gl.polygonOffset(1, 1); gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, b.i); each(() => gl.drawElements(gl.TRIANGLES, this.s.quads.length * 6, gl.UNSIGNED_INT, 0)); gl.disable(gl.POLYGON_OFFSET_FILL);
        at(0, b.lp, 3); gl.disableVertexAttribArray(1); gl.disableVertexAttribArray(2); gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
        [this.mesh && [b.e, this.s.lines, 0.4], [b.r, this.s.rim, 0.95]].forEach(l => { if (!l) return; gl.uniform4f(u.uLine, 0, 0, 0, l[2]); gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, l[0]); each(() => gl.drawElements(gl.LINES, l[1].length * 2, gl.UNSIGNED_INT, 0)); }); gl.disable(gl.BLEND);
      }
    };
    return new View(host);
  };
  /* the colour scale beside the block: as tall as it, with round values */
  const scale = (k, v) => { const [a, b] = range(v); if (!(a <= b)) return ''; const f = k === 'T' ? KIND.T.to : x => x, [lo, hi] = ends(k, v).map(f), c = pal(k), d = hi - lo < 10 ? 1 : 0, y = x => (hi > lo ? (1 - (x - lo) / (hi - lo)) * 100 : 0), top = [hi, lo]; return '<div class="s3sc"><div class="s3nm">' + NAMES.find(n => n[0] === k)[1] + (k === 'use' ? '' : ' [' + (k === 'T' ? ku('T') : 'MPa') + ']') + '</div><div class="s3bar" style="background:linear-gradient(' + c.slice().reverse().map((x, i) => x + ' ' + (i / c.length * 100).toFixed(2) + '% ' + ((i + 1) / c.length * 100).toFixed(2) + '%').join(',') + ')">' + top.map(e => '<b style="top:' + y(e) + '%">' + fmt(e, d) + '</b>').join('') + niceTicks(lo, hi, 7).filter(t => y(t) > 5 && y(t) < 95).map(t => '<i style="top:' + y(t).toFixed(2) + '%">' + fmt(t, d) + '</i>').join('') + '</div></div>'; };
  /* d: answer of 'sector3d', or nothing while it is not solved for this design */
  const draw = d => {
    const h = q('#s3pic'), s = d && d.surface; if (!h) return; h.hidden = !s; if (!s) return;
    if (!h.firstChild) h.innerHTML = '<div class="act"><span id="s3seg"></span><label>Channels <select id="s3n">' + [1, 3, 5].map(n => '<option' + (n === S.n ? ' selected' : '') + '>' + n + '</option>').join('') + '</select></label><label><input type="checkbox" id="s3mesh"' + (S.mesh ? ' checked' : '') + '> Mesh</label>' + '<button class="bt sm" id="s3home">Reset the view</button></div><div class="s3box"><div class="cad-v" id="s3gl"></div><div id="s3leg"></div></div><div id="s3none"></div><div class="hint">Hot face on top. One channel is solved and the ones beside it are copies of it, which is how the solve treats them. Both cut ends are left out of the picture, because the stress there comes from the cut and not from the engine. Drag to turn, shift and drag to move, click and scroll to zoom. The shape is the cold one. Stress is elastic.</div>';
    q('#s3seg').innerHTML = seg('s3k', S.k, true); q('#s3leg').innerHTML = scale(S.k, s[S.k]); q('#s3none').innerHTML = none(s[S.k]);
    const g = q('#s3gl'); if (!S.view || S.view.host !== g) { if (S.view) S.view.end(); S.view = make(g); } S.view.set(s, S.n); S.view.paint(S.k, S.mesh);
  };
  C.SEC3 = { range, seg, none, draw, view: () => S.view };
  document.addEventListener('click', e => {
    const b = e.target.closest('[data-s3k]'); if (b) { S.k = b.dataset.s3k; C.STAGE.structure.sector(); }
    if (e.target.closest('#s3home') && S.view) { [S.view.cam.yaw, S.view.cam.pitch] = HOME; S.view.fit(); }
  });
  document.addEventListener('change', e => { const t = e.target; if (t.id === 's3n') S.n = +t.value; else if (t.id === 's3mesh') S.mesh = t.checked; else return; C.STAGE.structure.sector(); });
})(CAE);
