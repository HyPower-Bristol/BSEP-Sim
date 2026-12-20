# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Desktop window start-up (bsep_sim/desktop.py): splash first, then the page; the real server runs, the window is a stand-in."""
import subprocess
import sys
import types

import pytest

from bsep_sim import desktop


def test_splash_lists_the_steps_and_has_the_hooks():
    for name in desktop.STEPS:
        assert name in desktop.SPLASH
    assert "function step(" in desktop.SPLASH and "function fail(" in desktop.SPLASH


def test_wait_reports_a_server_that_stopped():
    proc = subprocess.Popen([sys.executable, "-c", "raise SystemExit(3)"])
    proc.wait()
    with pytest.raises(RuntimeError, match="exit code 3"):
        desktop._wait("http://127.0.0.1:9/api/health", proc, timeout=2)


def test_run_shows_the_splash_then_loads_the_page(monkeypatch):
    calls = []

    class Win:
        def evaluate_js(self, code):
            calls.append(code)

        def load_url(self, url):
            calls.append("load " + url)

    fake = types.SimpleNamespace(settings={}, create_window=lambda title, html=None, **kw: (calls.append("html" if html else "url"), Win())[1],
                                 start=lambda func: func())
    monkeypatch.setitem(sys.modules, "webview", fake)
    port = desktop._free_port()
    assert desktop.run(port=port, workers=1) == 0
    assert calls[0] == "html"
    assert calls[1:5] == ["step(0)", "step(1)", "step(2)", "step(3)"]
    assert calls[5] == f"load http://127.0.0.1:{port}/cae/"
