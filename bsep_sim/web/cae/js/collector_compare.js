// Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
/* The simple, shape-tuned and topology-optimised fuel manifolds side by side in 3-D with their numbers, on one view angle. */
(function (C) {
  const { H } = C;
  const VS = 'attribute vec3 p,n; uniform mat3 m; uniform vec2 s; varying float l; void main(){vec3 q=m*p; l=abs(normalize(m*n).z); gl_Position=vec4(q.x*s.x,q.y*s.y,-q.z/200.,1.);}';
  const FS = 'precision mediump float; varying float l; void main(){gl_FragColor=vec4(vec3(.25,.55,.85)*(.35+.65*l),1.);}';
  /* one triangle soup with face normals, so that no index limit applies */
  const soup = v => {
    const out = new Float32Array(v.F.length * 6);
    for (let i = 0; i < v.F.length; i += 3) {
      const [a, b, c] = [0, 1, 2].map(k => v.V.slice(3 * v.F[i + k], 3 * v.F[i + k] + 3));
      const u = [0, 1, 2].map(k => b[k] - a[k]), w = [0, 1, 2].map(k => c[k] - a[k]);
      const n = [u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0]];
      [a, b, c].forEach((p, k) => out.set(p.concat(n), 6 * (i + k)));
    }
    return out;
  };
  const rows = (v, dp) => {
    if (v.error) return [['Not shown', v.error]];
    const f = v.flow, bar = f ? fmt(f.dp / 1e5, 2) + ' bar, ' + fmt(100 * f.dp / dp, 0) + ' % of the jacket' : 'NOT CHECKED: no CFD for this design';
    return [['Total pressure lost', f ? fmt(f.dp_total / 1e5, 2) + ' bar' : 'NOT CHECKED'], ['Static pressure drop', bar], ['Channel flows differ by', f ? fmt(100 * f.spread, 1) + ' %' : 'NOT CHECKED'], ['Slow part of the ring', f && f.dead != null ? fmt(100 * f.dead, 0) + ' %' : 'NOT CHECKED'],
      ['Two mesh sizes', f ? (f.agree ? 'agree' : 'do not agree: static drop differs ' + fmt(100 * f.difference.dp, 0) + ' %') : 'not run'],
      ['Averaging settled', f ? (f.settled ? 'yes' : 'no: halves differ ' + fmt(100 * f.unsettled, 1) + ' %, limit 1 %') : 'not run'],
      ['Passages', v.passages + ' of ' + fmt(v.bore, 1) + ' mm'], ['Fluid volume', fmt(v.volume / 1e3, 1) + ' cm3'], ['Added metal, 1 mm wall', fmt(v.metal / 1e3, 1) + ' cm3'],
      ['Unsupported roof', fmt(v.roof / 100, 1) + ' cm2'], ['Wall stress', 'NOT CHECKED']];
  };
  const open = d => {
    const box = document.createElement('div');
    box.id = 'colCompare';
    box.style.cssText = 'position:fixed;inset:5%;z-index:50;background:var(--surf);color:var(--ink);border:1px solid var(--line);border-radius:8px;display:flex;flex-direction:column;padding:10px;overflow:auto';
    const cols = 'display:grid;grid-template-columns:repeat(' + d.versions.length + ',1fr);gap:8px';
    box.innerHTML = '<div style="display:flex;justify-content:space-between"><b>Fuel manifold versions</b><button class="bt sm" data-colclose>Close</button></div>'
      + '<div style="' + cols + '">' + d.versions.map(v => '<b>' + H(v.name) + '</b>').join('') + '</div>'
      + '<canvas style="width:100%;flex:1;min-height:260px;cursor:grab;touch-action:none"></canvas><div style="' + cols + '">'
      + d.versions.map(v => '<div>' + rows(v, d.dp_jacket).map(r => '<div class="v3l">' + H(r[0]) + ': <b>' + H(String(r[1])) + '</b></div>').join('')
        + (v.error ? '' : '<div class="act"><button class="bt sm" data-coluse="' + v.key + '">Use this version</button></div>') + '</div>').join('')
      + '</div><div class="v3l">Fluid volumes, seen from the injector. Drag to turn, click and scroll to zoom. CFD is UNVALIDATED: no measurement exists. The unsupported roof is a cavity ceiling flatter than 40 deg when built from the injector end.</div>';
    document.body.appendChild(box);
    const cv = box.querySelector('canvas'), gl = cv.getContext('webgl');
    if (!gl) { cv.replaceWith(document.createTextNode('This browser gives no 3-D drawing.')); }
    let yaw = 0.5, pitch = 0.5, zoom = 1, last = null;
    const draw = () => {
      if (!gl || !box.isConnected) return;
      cv.width = cv.clientWidth * devicePixelRatio; cv.height = cv.clientHeight * devicePixelRatio;
      gl.enable(gl.DEPTH_TEST);
      /* the engine axis (x of the mesh) points at the viewer, the injector side first */
      const c = Math.cos(yaw), s = Math.sin(yaw), a = Math.cos(pitch), b = Math.sin(pitch);
      const m = [s, -b * c, -a * c, 0, a, -b, c, b * s, a * s];      // columns: the screen image of x, y and z
      gl.uniformMatrix3fv(loc.m, false, m);
      const w = cv.width / d.versions.length, k = zoom / (1.15 * R);
      meshes.forEach((mesh, i) => {
        gl.viewport(i * w, 0, w, cv.height);
        if (!mesh) return;
        gl.uniform2f(loc.s, k * Math.min(1, cv.height / w), k * Math.min(1, w / cv.height));
        gl.bindBuffer(gl.ARRAY_BUFFER, mesh.buf);
        gl.vertexAttribPointer(loc.p, 3, gl.FLOAT, false, 24, 0); gl.vertexAttribPointer(loc.n, 3, gl.FLOAT, false, 24, 12);
        gl.drawArrays(gl.TRIANGLES, 0, mesh.n);
      });
    };
    let loc, meshes, R = 1;
    if (gl) {
      const prog = gl.createProgram();
      for (const [type, src] of [[gl.VERTEX_SHADER, VS], [gl.FRAGMENT_SHADER, FS]]) { const sh = gl.createShader(type); gl.shaderSource(sh, src); gl.compileShader(sh); gl.attachShader(prog, sh); }
      gl.linkProgram(prog); gl.useProgram(prog);
      loc = { p: gl.getAttribLocation(prog, 'p'), n: gl.getAttribLocation(prog, 'n'), m: gl.getUniformLocation(prog, 'm'), s: gl.getUniformLocation(prog, 's') };
      gl.enableVertexAttribArray(loc.p); gl.enableVertexAttribArray(loc.n);
      meshes = d.versions.map(v => {
        if (v.error) return null;
        for (let i = 0; i < v.V.length; i += 3) R = Math.max(R, Math.hypot(v.V[i + 1], v.V[i + 2]));
        const data = soup(v), buf = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, buf); gl.bufferData(gl.ARRAY_BUFFER, data, gl.STATIC_DRAW);
        return { buf, n: data.length / 6 };
      });
    }
    cv.onpointerdown = e => { last = [e.clientX, e.clientY]; cv.setPointerCapture(e.pointerId); };
    cv.onpointerup = () => { last = null; };
    cv.onpointermove = e => { if (!last) return; yaw += (e.clientX - last[0]) / 150; pitch = Math.max(-1.5, Math.min(1.5, pitch + (e.clientY - last[1]) / 150)); last = [e.clientX, e.clientY]; draw(); };
    cv.onwheel = e => { if (!C.wheelZooms(cv, e)) return; e.preventDefault(); zoom = Math.max(0.5, Math.min(8, zoom * Math.exp(-e.deltaY / 500))); draw(); };
    new ResizeObserver(draw).observe(box);
    draw();
  };
  const close = () => { const b = document.getElementById('colCompare'); if (b) b.remove(); };
  document.addEventListener('keydown', e => { if (e.key === 'Escape') close(); });
  C.collectorCompare = { open, close };
})(CAE);
