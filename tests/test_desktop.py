# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Desktop window start-up (bsep_sim/desktop.py): splash first, then the page; the real server runs, the window is a stand-in."""
import os
import socket
import subprocess
import sys
import threading
import time
import types
from pathlib import Path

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


def test_wait_goes_on_when_it_reads_its_own_request():
    """While nothing listens on the port the system can connect the client to itself, and the answer is the request (issue 245)."""
    seen, closed = [], []
    with socket.create_server(("127.0.0.1", 0)) as srv:
        srv.settimeout(20)

        def serve():
            for k in range(4):
                c, _ = srv.accept()
                with c:
                    c.settimeout(20)
                    ask = c.recv(4096)
                    seen.append(ask)
                    if k == 3:
                        c.sendall(b'HTTP/1.1 200 OK\r\nContent-Length: 11\r\nConnection: close\r\n\r\n{"ready":1}')
                    else:
                        c.sendall(ask)
                        closed.append(c.recv(1) == b"")      # the client has let go of the port before it tries again

        t = threading.Thread(target=serve, daemon=True)
        t.start()
        desktop._wait(f"http://127.0.0.1:{srv.getsockname()[1]}/api/health", types.SimpleNamespace(poll=lambda: None), timeout=20, ok=lambda h: h["ready"] == 1)
        t.join(20)
    assert len(seen) == 4 and closed == [True] * 3


def test_any_start_up_error_reaches_the_splash_screen(monkeypatch):
    calls = []
    win = types.SimpleNamespace(evaluate_js=calls.append, load_url=lambda url: calls.append("load"))
    monkeypatch.setitem(sys.modules, "webview", types.SimpleNamespace(settings={}, create_window=lambda *a, **k: win, start=lambda func: func()))
    monkeypatch.setattr(desktop.subprocess, "Popen", lambda *a, **k: None)
    monkeypatch.setattr(desktop, "_stop", lambda proc: None)

    def broken(*a, **k):
        raise KeyError("ready")

    monkeypatch.setattr(desktop, "_wait", broken)
    desktop.run(port=1)
    assert calls[-1].startswith("fail(") and "KeyError" in calls[-1]


def test_a_computer_without_a_window_toolkit_is_told_what_is_missing(monkeypatch, capsys):
    """Linux without GTK or Qt ended in a traceback (issue 298)."""
    class WebViewException(Exception):
        pass

    def start(func):
        raise WebViewException("You must have either QT or GTK with Python extensions installed in order to use pywebview.")

    monkeypatch.setitem(sys.modules, "webview", types.SimpleNamespace(settings={}, create_window=lambda *a, **k: None, start=start))
    monkeypatch.setattr(desktop.subprocess, "Popen", lambda *a, **k: None)
    monkeypatch.setattr(desktop, "_stop", lambda proc: None)
    assert desktop.run(port=1) == 1
    said = capsys.readouterr().err
    assert "GTK" in said and "bsep serve" in said and "Traceback" not in said
    monkeypatch.setitem(sys.modules, "webview", None)      # the package itself is missing
    assert desktop.run(port=1) == 1 and "pip install pywebview" in capsys.readouterr().err
    monkeypatch.setattr(desktop, "_run", lambda *a: 1 / 0)
    with pytest.raises(ZeroDivisionError):
        desktop.run(port=1)


@pytest.mark.skipif(desktop.WINDOWS, reason="process groups of POSIX")
@pytest.mark.parametrize("stubborn", [False, True])
def test_the_server_ends_when_the_window_is_killed(stubborn):
    """The window's process is killed, so it runs none of its own code: the server and a child of it end all the same, also one that ignores the request."""
    ignore = "signal.signal(signal.SIGTERM, signal.SIG_IGN); " if stubborn else ""
    server = ("import signal, subprocess, sys, time\n"
              "from bsep_sim import desktop\n"
              f"{ignore.strip('; ')}\n"
              f"worker = subprocess.Popen([sys.executable, '-c', 'import signal, time; {ignore}time.sleep(60)'], stdin=subprocess.DEVNULL)\n"
              "desktop.end_with_parent(grace=1.0)\n"
              "print(worker.pid, flush=True)\n"
              "time.sleep(60)\n")
    window = ("import subprocess, sys, time\n"
              f"p = subprocess.Popen([sys.executable, '-c', {server!r}], stdin=subprocess.PIPE, stdout=subprocess.PIPE, start_new_session=True)\n"
              "print(p.pid, p.stdout.readline().decode().strip(), flush=True)\n"
              "time.sleep(60)\n")
    proc = subprocess.Popen([sys.executable, "-c", window], stdout=subprocess.PIPE, text=True, encoding="utf-8")
    try:
        pids = [int(x) for x in proc.stdout.readline().split()]
        assert len(pids) == 2 and all(map(_alive, pids))
    finally:
        proc.kill()
        proc.wait()
    end = time.monotonic() + 30
    while any(map(_alive, pids)) and time.monotonic() < end:
        time.sleep(0.1)
    assert not any(map(_alive, pids))


def _alive(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    try:      # ended and not yet collected
        return Path(f"/proc/{pid}/stat").read_text(encoding="ascii", errors="replace").split(") ")[-1][0] != "Z"
    except OSError:
        return True
