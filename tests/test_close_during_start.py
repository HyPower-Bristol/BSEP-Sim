# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Closing the app while its server starts (issue 147): it ends at once and Python reports no leaked semaphores."""
import os
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.skipif(sys.platform == "win32", reason="the desktop window stops the server with taskkill on Windows")
@pytest.mark.parametrize("after", [0.0, 1.5])
def test_a_close_during_start_up_leaves_no_semaphores(after):
    """after: seconds from the first answer of the port, when the workers are still starting, or from their start."""
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    p = subprocess.Popen([sys.executable, "-m", "bsep_sim.cli", "serve", "--port", str(port), "--workers", "2"], cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", start_new_session=True)
    try:
        for _ in range(600):
            with socket.socket() as s:
                if s.connect_ex(("127.0.0.1", port)) == 0:
                    break
            assert p.poll() is None, p.communicate()[0]
            time.sleep(0.1)
        time.sleep(after)
        os.killpg(p.pid, signal.SIGTERM)      # as bsep_sim/desktop.py does
        out, _ = p.communicate(timeout=10)      # the desktop window waits as long before it kills the process
    finally:
        if p.poll() is None:
            os.killpg(p.pid, signal.SIGKILL)
    assert "leaked" not in out and "Traceback" not in out, out
