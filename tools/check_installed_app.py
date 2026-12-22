# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Start the app's server from an installed BSEP-Sim and check that it opens the example engines (CI wheel job).

    PYTHON_OF_THE_INSTALL tools/check_installed_app.py       # run it from an empty folder outside the repository
"""
import json
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

sys.path = [p for p in sys.path if Path(p or ".").resolve() != Path(__file__).resolve().parent]


def main():
    import bsep_sim
    where = Path(bsep_sim.__file__).resolve().parent
    if (where.parent / "pyproject.toml").exists():
        sys.exit(f"{where} is a clone, this check is for an installed wheel")
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    srv = subprocess.Popen([sys.executable, "-m", "bsep_sim.cli", "serve", "--port", str(port)])
    get = lambda p: urllib.request.urlopen(f"http://127.0.0.1:{port}{p}", timeout=60).read()  # noqa: E731
    try:
        for _ in range(240):
            if srv.poll() is not None:
                sys.exit(f"the server stopped with code {srv.returncode}")
            try:
                if json.loads(get("/api/health"))["ready"] >= 1:
                    break
            except OSError:
                pass
            time.sleep(0.5)
        else:
            sys.exit("the server was not ready in 2 minutes")
        names = [p["name"] for p in json.loads(get("/api/presets"))["presets"]]
        assert "demo_3kN_40bar" in names and len(names) >= 7, names
        for n in names:
            assert json.loads(get(f"/api/presets/{n}")), n
        assert json.loads(get("/api/flight/example"))["config"]["body"]
        assert b"BSEP-Sim" in get("/cae/") and get("/cae/js/main.js")
        print(f"{len(names)} example engines, the flight example and the page open from {where}")
    finally:
        srv.terminate()
        srv.wait(30)


if __name__ == "__main__":
    main()
