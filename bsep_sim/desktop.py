# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""BSEP-Sim as a desktop window: runs the live server in a child process and shows /cae in a native web view (pywebview)."""
from __future__ import annotations

import http.client
import json
import os
from pathlib import Path
import signal
import socket
import subprocess
import sys
import threading
import time
import urllib.request

WINDOWS = sys.platform == "win32"


def _free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _wait(url, proc, timeout=120.0, ok=None):
    """Poll url until it answers (and ok(body) is true when given). Raises RuntimeError if the server stops or the time runs out."""
    t0 = time.time()
    while time.time() - t0 < timeout:
        if proc.poll() is not None:
            raise RuntimeError(f"the BSEP-Sim server stopped while starting (exit code {proc.returncode})")
        try:
            with urllib.request.urlopen(url, timeout=2) as r:
                if ok is None or ok(json.loads(r.read().decode("utf-8", "replace") or "{}")):
                    return
        except (OSError, ValueError, http.client.HTTPException):
            pass        # HTTPException: while nothing listens, the system can connect the client to its own port, and it reads its own request
        time.sleep(0.3)
    raise RuntimeError(f"the BSEP-Sim server did not answer within {timeout:.0f} s")


STEPS = ["Starting the server", "Server answering", "Calculation workers ready", "Opening the model"]

SPLASH = """<!DOCTYPE html><html><head><meta charset="utf-8"><title>BSEP-Sim</title><style>
html,body{margin:0;height:100%;background:#fff;color:#1d2a3a;font-family:-apple-system,"Segoe UI",system-ui,sans-serif}
body{display:flex;align-items:center;justify-content:center}.b{width:min(420px,86vw)}
.n{display:flex;align-items:center;gap:10px;font-size:22px;font-weight:600;margin-bottom:22px}.n svg{width:72px;height:30px;margin-right:4px}
.bar{height:6px;background:#e6e8ec;overflow:hidden}.bar i{display:block;height:100%;width:0;background:#bf2026;transition:width .3s ease-out}
ul{margin:16px 0 0;padding:0;list-style:none;font-size:12.5px;color:#7a8594}li{display:flex;gap:9px;align-items:center;height:20px}
li:before{content:"";width:8px;height:8px;border:1px solid #a9b1bc;border-radius:50%}li.on{color:#1d2a3a}li.on:before{border-color:#bf2026;animation:p 1s ease-in-out infinite}
li.done{color:#4a5565}li.done:before{background:#bf2026;border-color:#bf2026}#e{margin-top:14px;font-size:12.5px;color:#bf2026}
@keyframes p{50%{opacity:.35}}@media (prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}
</style></head><body><div class="b"><div class="n">__MARK__BSEP-Sim/CAE</div>
<div class="bar"><i id="f"></i></div><ul id="s"></ul><div id="e"></div></div><script>
var S=__STEPS__,t0=Date.now(),k=0;document.getElementById('s').innerHTML=S.map(function(x){return '<li>'+x+'</li>'}).join('');
function draw(){var n=S.length,c=Math.min(k,n),cr=c<n?(1-Math.exp(-(Date.now()-t0)/6000))*0.85:0;document.getElementById('f').style.width=Math.min(100,(c+cr)/n*100)+'%';
var li=document.querySelectorAll('li');for(var i=0;i<li.length;i++)li[i].className=i<c?'done':i==c?'on':''}
function step(i){if(i+1>k){k=i+1;t0=Date.now()}draw()}function fail(m){document.getElementById('e').textContent=m}setInterval(draw,150);draw();
</script></body></html>""".replace("__STEPS__", json.dumps(STEPS)).replace("__MARK__", (Path(__file__).parent / "web" / "cae" / "img" / "bsep-mark.svg").read_text(encoding="utf-8").strip())


def _stop(proc):
    if proc.poll() is not None:
        return
    if WINDOWS:
        subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True)
        return
    try:
        os.killpg(proc.pid, signal.SIGTERM)
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass


NO_WINDOW = ("bsep app cannot open a window: {why}\n{fix}\n"
             "Without a window, run  bsep serve  and open http://127.0.0.1:8765/cae/ in a browser.")
FIX_LINUX = "On Linux the window needs GTK (packages python3-gi and gir1.2-webkit2-4.1) or Qt (pip install \"pywebview[qt]\")."


def _no_window(e):
    """The message for a computer that cannot show the window, None for any other error."""
    name = (getattr(e, "name", None) or "").split(".")[0]
    if isinstance(e, ModuleNotFoundError) and name in ("webview", "gi", "qtpy", "PyQt5", "PyQt6", "PySide6"):
        return NO_WINDOW.format(why=f"the Python package {name} is not installed.", fix="Install it with  pip install pywebview" if name == "webview" else FIX_LINUX)
    if type(e).__name__ == "WebViewException":
        return NO_WINDOW.format(why=str(e).strip().rstrip(".") + ".", fix=FIX_LINUX)
    return None


def end_with_parent(fd=0, grace=10.0):
    """For the server that the window starts: ends it, and its workers, when the window's process goes, however it goes. The pipe that
    the window holds open then closes. Not on Windows, where the server can stay behind."""
    def watch():
        while os.read(fd, 4096):
            pass
        os.killpg(0, signal.SIGTERM)      # the server has a process group of its own
        time.sleep(grace)
        os.killpg(0, signal.SIGKILL)

    threading.Thread(target=watch, daemon=True).start()


def run(page="/cae/", workers=2, port=None):
    try:
        return _run(page, workers, port)
    except Exception as e:      # noqa: BLE001 - only a missing window toolkit is answered here
        text = _no_window(e)
        if text is None:
            raise
        print(text, file=sys.stderr)
        return 1


def _run(page, workers, port):
    import webview

    port = port or _free_port()
    cmd = [sys.executable, "-m", "bsep_sim.cli", "serve", "--port", str(port), "--workers", str(workers)]
    proc = subprocess.Popen(cmd, creationflags=subprocess.CREATE_NEW_PROCESS_GROUP) if WINDOWS else \
        subprocess.Popen(cmd, start_new_session=True, stdin=subprocess.PIPE, env=dict(os.environ, BSEP_APP_PIPE="1"))
    try:
        base = f"http://127.0.0.1:{port}"
        webview.settings["ALLOW_DOWNLOADS"] = True
        window = webview.create_window("BSEP-Sim", html=SPLASH, width=1440, height=900, min_size=(800, 600))

        def js(code):
            try:
                window.evaluate_js(code)
            except Exception:
                pass

        def boot():
            try:
                js("step(0)")
                _wait(base + "/api/health", proc)
                js("step(1)")
                try:
                    _wait(base + "/api/health", proc, timeout=240.0, ok=lambda h: h.get("ready", 0) >= h.get("workers", 1))
                except RuntimeError:
                    if proc.poll() is not None:
                        raise
                js("step(2)")
                js("step(3)")
                window.load_url(base + page)
            except Exception as e:      # noqa: BLE001 - shown on the splash screen, which would stay up without a word
                js("fail(%s)" % json.dumps(str(e) if isinstance(e, RuntimeError) else f"{type(e).__name__}: {e}"))

        webview.start(boot)
    finally:
        _stop(proc)
    return 0
