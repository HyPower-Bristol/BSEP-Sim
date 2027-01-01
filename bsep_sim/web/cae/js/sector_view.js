// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* BSEP-Sim/CAE: 5.3 the solved 3-D sector of the wall as a picture (surface of the server task 'sector3d'), coloured by temperature or stress, and the names, ranges
   and legends of the stress fields, which the 2-D wall cell shares. The camera and the canvas are those of the CAD part viewer (cad.js). */
(function (C) {
  const { q, H } = C, S = { k: 'vm', view: null }, NAMES = [['T', 'Temperature'], ['vm', 'von Mises'], ['hoop', 'Hoop'], ['axial', 'Axial'], ['use', 'Stress / yield']];
  const range = v => v.reduce((a, x) => (x == null ? a : [Math.min(a[0], x), Math.max(a[1], x)]), [Infinity, -Infinity]);
  const seg = (attr, on, all) => '<div class="seg" role="group" aria-label="Colour">' + NAMES.filter(n => all || n[0] !== 'T').map(n => '<button data-' + attr + '="' + n[0] + '" aria-pressed="' + (n[0] === on) + '" class="' + (n[0] === on ? 'on' : '') + '">' + n[1] + '</button>').join('') + '</div>';
  const legend = (k, v) => { const [lo, hi] = range(v), none = v.some(x => x == null); return (lo <= hi ? C.legBar(lo, hi, k === 'T' ? 'K' : k === 'use' ? 'of yield' : 'MPa', k === 'use' ? 2 : 0) : '') + (none ? '<span class="hint" style="padding:0 6px">Grey: NOT CHECKED, outside the strength data</span>' : ''); };

  const VS = 'attribute vec3 aP;attribute vec3 aN;attribute float aV;uniform mat4 uMVP;varying vec3 vN;varying float vV;void main(){vN=aN;vV=aV;gl_Position=uMVP*vec4(aP,1.0);}';
  const FS = 'precision highp float;varying vec3 vN;varying float vV;uniform sampler2D uLut;uniform float uNB;uniform float uLine;uniform vec3 uNone;uniform vec3 uEye;uniform vec3 uUp;uniform vec3 uRight;'
    + 'void main(){if(uLine>0.5){gl_FragColor=vec4(0.0,0.0,0.0,1.0);return;}vec3 c=uNone;if(vV>-0.5)c=texture2D(uLut,vec2((floor(clamp(vV,0.0,0.9999)*uNB)+0.5)/uNB,0.5)).rgb;'
    + 'vec3 n=normalize(vN);if(dot(n,uEye)<0.0)n=-n;gl_FragColor=vec4(c*(0.62+0.42*max(dot(n,normalize(uEye+0.55*uUp-0.5*uRight)),0.0)),1.0);}';
  const rgb = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16)), HOME = [-0.7, 0.55];
  let View = null;
  const make = host => {
    View = View || class extends C.CadMesh {
      constructor(h) { super(h, 'Solved wall sector', [VS, FS, ['aP', 'aN', 'aV']]); [this.cam.yaw, this.cam.pitch] = HOME; if (this.gl) this.lut = this.gl.createTexture(); }
      /* every quad has its own four corners, so its normal is flat and a corner without a value greys only the quads round it */
      set(s) {
        if (!this.gl || this.s === s) return; this.free(); this.s = s; const gl = this.gl, B = (t, d) => this.G.buf(gl, t, d), n = s.quads.length, P = new Float32Array(n * 12), N = new Float32Array(n * 12), I = new Uint32Array(n * 6), E = new Uint32Array(n * 8);
        s.quads.forEach((f, i) => {
          const p = f.map(j => s.p[j]), a = p[2].map((v, k) => v - p[0][k]), b = p[3].map((v, k) => v - p[1][k]), m = [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]], o = 4 * i;
          p.forEach((c, k) => { P.set(c, (o + k) * 3); N.set(m, (o + k) * 3); }); I.set([o, o + 1, o + 2, o, o + 2, o + 3], 6 * i); E.set([o, o + 1, o + 1, o + 2, o + 2, o + 3, o + 3, o], 8 * i);
        });
        const lo = [0, 1, 2].map(k => Math.min(...s.p.map(c => c[k]))), hi = [0, 1, 2].map(k => Math.max(...s.p.map(c => c[k])));
        this.b = { p: B(gl.ARRAY_BUFFER, P), n: B(gl.ARRAY_BUFFER, N), v: B(gl.ARRAY_BUFFER, new Float32Array(n * 4)), i: B(gl.ELEMENT_ARRAY_BUFFER, I), e: B(gl.ELEMENT_ARRAY_BUFFER, E) }; this.nq = n; this.c = lo.map((v, i) => (v + hi[i]) / 2); this.R = Math.hypot(...lo.map((v, i) => hi[i] - v)) / 2;
      }
      paint(k) {
        if (!this.b) return; const gl = this.gl, s = this.s, v = s[k], [lo, hi] = range(v), w = hi - lo || 1, out = new Float32Array(this.nq * 4), nb = C.NB(), lut = new Uint8Array(nb * 4);
        s.quads.forEach((f, i) => { const none = f.some(j => v[j] == null); f.forEach((j, m) => { out[4 * i + m] = none ? -1 : (v[j] - lo) / w; }); }); C.palN(nb).forEach((c, i) => lut.set([...rgb(c), 255], 4 * i)); this.nb = nb;
        gl.bindBuffer(gl.ARRAY_BUFFER, this.b.v); gl.bufferData(gl.ARRAY_BUFFER, out, gl.STATIC_DRAW); gl.bindTexture(gl.TEXTURE_2D, this.lut); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, nb, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE, lut);
        [[gl.TEXTURE_MIN_FILTER, gl.NEAREST], [gl.TEXTURE_MAG_FILTER, gl.NEAREST], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]].forEach(a => gl.texParameteri(gl.TEXTURE_2D, a[0], a[1])); this.draw();
      }
      draw() {
        const v3 = this.begin(); if (!v3) return; const { gl, u } = v3, b = this.b, at = (i, x, n) => { gl.bindBuffer(gl.ARRAY_BUFFER, x); gl.enableVertexAttribArray(i); gl.vertexAttribPointer(i, n, gl.FLOAT, false, 0, 0); };
        at(0, b.p, 3); at(1, b.n, 3); at(2, b.v, 1); gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, this.lut); gl.uniform1i(u.uLut, 0); gl.uniform1f(u.uNB, this.nb); gl.uniform3f(u.uNone, 0.55, 0.57, 0.6);
        gl.enable(gl.POLYGON_OFFSET_FILL); gl.polygonOffset(1, 1); gl.uniform1f(u.uLine, 0); gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, b.i); gl.drawElements(gl.TRIANGLES, this.nq * 6, gl.UNSIGNED_INT, 0); gl.disable(gl.POLYGON_OFFSET_FILL);
        gl.uniform1f(u.uLine, 1); gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, b.e); gl.drawElements(gl.LINES, this.nq * 8, gl.UNSIGNED_INT, 0);
      }
    };
    return new View(host);
  };
  /* d: answer of 'sector3d', or nothing while it is not solved for this design */
  const draw = d => {
    const h = q('#s3pic'), s = d && d.surface; if (!h) return; h.hidden = !s; if (!s) return;
    if (!h.firstChild) h.innerHTML = '<div class="act"><span id="s3seg"></span><button class="bt sm" id="s3home">Reset the view</button></div><div class="cad-v" id="s3gl"></div><div class="act" id="s3leg"></div><div class="hint">Hot face on top, channel in the middle. Drag to turn, shift and drag to move, click and scroll to zoom. The shape is the cold one. Stress is elastic.</div>';
    q('#s3seg').innerHTML = seg('s3k', S.k, true); q('#s3leg').innerHTML = legend(S.k, s[S.k]);
    const g = q('#s3gl'); if (!S.view || S.view.host !== g) { if (S.view) S.view.end(); S.view = make(g); } S.view.set(s); S.view.paint(S.k);
  };
  C.SEC3 = { range, seg, legend, draw, view: () => S.view };
  document.addEventListener('click', e => {
    const b = e.target.closest('[data-s3k]'); if (b) { S.k = b.dataset.s3k; C.STAGE.structure.sector(); }
    if (e.target.closest('#s3home') && S.view) { [S.view.cam.yaw, S.view.cam.pitch] = HOME; S.view.fit(); }
  });
})(CAE);
