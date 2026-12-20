# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Material curves endpoint (bsep_sim/server/materials_curves.py): grid inside each span, sources, limits, route."""
import json
import threading
import time
import urllib.error
import urllib.request

import numpy as np
import pytest

from bsep_sim.materials import registry as rg
from bsep_sim.server import materials_curves as mc


@pytest.mark.parametrize("name", rg.NAMES)
def test_grid_inside_span_and_matches_registry(name):
    m, r = rg.get(name), mc.curves(name, 25)
    assert set(r["curves"]) == set(m.props)
    for p, c in r["curves"].items():
        lo, hi = m.props[p].span
        assert c["span"] == [lo, hi] and c["source"] and c["unit"]
        assert min(c["T"]) >= lo and max(c["T"]) <= hi and len(c["T"]) == len(c["v"])
        assert len(c["T"]) == (1 if hi - lo < 1e-9 else 25)
        assert np.allclose(c["v"], [m.props[p].at(t) for t in c["T"]])
        assert np.all(np.isfinite(c["v"]))


def test_limits_and_missing():
    r = mc.curves("GRCop84_wrought")
    assert r["limits"]["T_wg_limit"]["value"] == 973.0 and r["limits"]["T_wg_limit"]["basis"]
    assert r["limits"]["melt"]["value"] == 1353.15 and "solidus" in r["limits"]["melt"]["kind"]
    assert r["limits"]["T_wg_caution"]["value"] == 973.0 and r["missing"] == []
    a = mc.curves("AlSi10Mg_LPBF_asbuilt_0deg")
    assert a["limits"]["T_wg_limit"]["value"] is None and "E" in a["missing"] and "thermal_strain" in a["missing"]


def test_n_is_clamped_and_unknown_raises():
    assert len(mc.curves("OFHC_wrought", 1)["curves"]["k"]["T"]) == mc.N_MIN
    assert len(mc.curves("OFHC_wrought", 10**6)["curves"]["k"]["T"]) == mc.N_MAX
    with pytest.raises(ValueError):
        mc.curves("nope")


def test_route():
    pytest.importorskip("fastapi")
    uvicorn = pytest.importorskip("uvicorn")
    import socket
    from bsep_sim.server.app import create_app
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    srv = uvicorn.Server(uvicorn.Config(create_app(workers=1, warm=False), host="127.0.0.1", port=port, log_level="warning"))
    th = threading.Thread(target=srv.run, daemon=True)
    th.start()
    base, t0 = f"http://127.0.0.1:{port}", time.time()
    while time.time() - t0 < 60:
        try:
            urllib.request.urlopen(base + "/api/health", timeout=2)
            break
        except Exception:       # noqa: BLE001
            time.sleep(0.3)
    try:
        d = json.load(urllib.request.urlopen(base + "/api/materials/Haynes282_wrought_twostepaged/curves?n=10"))
        assert d["liner"] == "Haynes282_wrought_twostepaged" and len(d["curves"]["yield"]["T"]) == 10
        assert d["limits"]["T_wg_limit"]["value"] == 1255.15
        with pytest.raises(urllib.error.HTTPError) as e:
            urllib.request.urlopen(base + "/api/materials/nope/curves")
        assert e.value.code == 404 and json.loads(e.value.read())["error"]["code"] == "not_found"
        assert json.load(urllib.request.urlopen(base + "/api/materials/trade"))["rows"] is not None
    finally:
        srv.should_exit = True
        th.join(10)
