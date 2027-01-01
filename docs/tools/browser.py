# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Headless Chrome over its debugging socket, for the wiki screenshots. Needs Chrome or Chromium, websockets and Pillow (both come with BSEP-Sim)."""
from __future__ import annotations

import base64
import io
import json
import os
import shutil
import socket
import subprocess
import tempfile
import time
import urllib.request
from pathlib import Path

from PIL import Image
from websockets.sync.client import connect

CANDIDATES = ("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", "/Applications/Chromium.app/Contents/MacOS/Chromium",
              r"C:\Program Files\Google\Chrome\Application\chrome.exe", "google-chrome", "chromium", "chromium-browser")


def find_chrome() -> str:
    for c in (os.environ.get("CHROME"), *CANDIDATES):
        if c and (Path(c).is_file() or shutil.which(c)):
            return c
    raise SystemExit("Chrome was not found. Set the CHROME environment variable to its path.")


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Browser:
    def __enter__(self):
        self.profile = tempfile.mkdtemp(prefix="bsep-shots-")
        port = free_port()
        self.proc = subprocess.Popen([find_chrome(), "--headless=new", f"--remote-debugging-port={port}", f"--user-data-dir={self.profile}",
                                      "--no-first-run", "--hide-scrollbars", "--mute-audio", "--use-angle=swiftshader", *(["--no-sandbox"] if getattr(os, "geteuid", lambda: 1)() == 0 else []), "about:blank"],
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(100):
            try:
                tabs = json.load(urllib.request.urlopen(f"http://127.0.0.1:{port}/json"))
                url = next(t["webSocketDebuggerUrl"] for t in tabs if t["type"] == "page")
                break
            except (OSError, StopIteration):
                time.sleep(0.1)
        else:
            raise RuntimeError("Chrome did not start")
        self.ws, self.n = connect(url, max_size=None), 0
        self.call("Page.enable")
        return self

    def __exit__(self, *exc):
        self.ws.close()
        self.proc.terminate()
        self.proc.wait()
        shutil.rmtree(self.profile, ignore_errors=True)

    def call(self, method, **params):
        self.n += 1
        self.ws.send(json.dumps(dict(id=self.n, method=method, params=params)))
        while True:
            m = json.loads(self.ws.recv(timeout=60))
            if m.get("id") == self.n:
                if "error" in m:
                    raise RuntimeError(f"{method}: {m['error']}")
                return m["result"]

    def size(self, width, height, scale=1.0, mobile=False):
        self.call("Emulation.setDeviceMetricsOverride", width=width, height=height, deviceScaleFactor=scale, mobile=mobile)

    def dark(self, on):
        self.call("Emulation.setEmulatedMedia", features=[dict(name="prefers-color-scheme", value="dark" if on else "light")])

    def js(self, expr):
        r = self.call("Runtime.evaluate", expression=expr, awaitPromise=True, returnByValue=True)
        if "exceptionDetails" in r:
            raise RuntimeError(f"{expr[:120]}: {r['exceptionDetails'].get('exception', {}).get('description', r['exceptionDetails'])}")
        return r["result"].get("value")

    def goto(self, url):
        self.call("Page.navigate", url=url)
        self.wait(f"document.readyState==='complete' && location.href.split('#')[0]==={json.dumps(url.split('#')[0])}")

    def wait(self, expr, timeout=90):
        end = time.time() + timeout
        while time.time() < end:
            try:
                if self.js(expr):
                    return
            except RuntimeError:
                pass                      # the page is between documents
            time.sleep(0.2)
        raise TimeoutError(f"waited {timeout} s for: {expr}")

    def shot(self, path, clip=None, quality=82, height=None):
        """clip: CSS selectors whose joint box is taken, or None for the window. `height` cuts the box off below. The suffix sets the format,
        .webp or .png."""
        kw = {}
        if clip:
            box = self.js(f"(()=>{{const r=[...document.querySelectorAll({json.dumps(clip)})].map(e=>e.getBoundingClientRect()).filter(r=>r.width>4);"
                          "if(!r.length)return null;const x=Math.min(...r.map(r=>r.left)),y=Math.min(...r.map(r=>r.top));"
                          "return [x+scrollX,y+scrollY,Math.max(...r.map(r=>r.right))-x,Math.max(...r.map(r=>r.bottom))-y]})()")
            if box and height:
                box[3] = min(box[3], height)
            if not box or box[2] < 5 or box[3] < 5:
                raise RuntimeError(f"nothing to capture at {clip}")
            kw["clip"] = dict(x=box[0], y=box[1], width=box[2], height=box[3], scale=1)
        img = Image.open(io.BytesIO(base64.b64decode(self.call("Page.captureScreenshot", format="png", **kw)["data"]))).convert("RGB")
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        img.save(path, **(dict(quality=quality, method=6) if path.suffix == ".webp" else {}))
        return path
