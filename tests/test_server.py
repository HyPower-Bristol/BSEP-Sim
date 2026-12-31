# Copyright (C) 2026 the BSEP-Sim authors (see AUTHORS)
# SPDX-License-Identifier: GPL-3.0-or-later
"""Live server: inputs, quantity states, tiers, table-versus-direct, WebSocket protocol (docs/models/live-server.md)."""
import asyncio
import json
import shutil
import threading
import time
import urllib.error
import urllib.request

import pytest
import yaml

pytest.importorskip("fastapi")
pytest.importorskip("uvicorn")
websockets = pytest.importorskip("websockets")

from bsep_sim.engine import analysis as an  # noqa: E402
from bsep_sim.server import compute, inputs, jsonio, perf, quantities, workers  # noqa: E402

DEMO = inputs.CONFIGS / "demo_3kN_40bar.yaml"


@pytest.fixture(scope="module")
def d():
    return yaml.safe_load(DEMO.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def cfg(d):
    c, errs = inputs.validate(d)
    assert not errs
    return c


def test_json_nan_and_numpy():
    import numpy as np
    s = jsonio.dumps({"a": float("nan"), "b": np.array([1.0, np.inf]), "c": np.float64(2.5), "d": np.int64(3)})
    assert json.loads(s) == {"a": None, "b": [1.0, None], "c": 2.5, "d": 3}


def test_patch_paths_and_errors_tied_to_fields(d):
    p = inputs.apply_patch(d, {"cooling.0.n_stations": 200, "operating.pc": 5e6})
    assert p["cooling"][0]["n_stations"] == 200 and d["cooling"][0]["n_stations"] == 120
    cfg, errs = inputs.validate(inputs.apply_patch(d, {"cooling.0.n_stations": 5000, "operating.pc": -1, "chamber.bogus": 1}))
    assert cfg is None
    paths = {e["path"] for e in errs}
    assert {"cooling.0.n_stations", "operating.pc", "chamber.bogus"} <= paths


def test_input_limits_and_safe_paths(d):
    with pytest.raises(inputs.InputError):
        inputs.check_size({"a": "x" * 5000})
    deep = cur = {}
    for _ in range(30):
        cur["k"] = {}
        cur = cur["k"]
    with pytest.raises(inputs.InputError):
        inputs.check_size(deep)
    _, errs = inputs.validate(inputs.apply_patch(d, {"gas_side.ratio_table": "/etc/passwd"}))
    assert errs and errs[0]["path"] == "gas_side.ratio_table"
    _, errs = inputs.validate(inputs.apply_patch(d, {"gas_side.ratio_table": "../../../etc/passwd"}))
    assert errs
    for bad in ("../x", "a/b", ".hidden", "", "x" * 200):
        with pytest.raises(inputs.InputError):
            inputs.safe_child(inputs.DESIGNS, bad)


def test_ipa_memo_is_identical():
    from bsep_sim.thermochem import cea
    raw = cea.ipa_card_enthalpy
    ref = [raw("chao_rossini_1965", T, 101325.0 * k) for T, k in ((300.0, 1), (310.0, 50), (293.15, 1))]
    perf.install()
    got = [cea.ipa_card_enthalpy("chao_rossini_1965", T, 101325.0 * k) for T, k in ((300.0, 1), (310.0, 50), (293.15, 1))]
    assert ref == got and cea.ipa_card_enthalpy("chao_rossini_1965", 300.0, 101325.0) == ref[0]


def test_git_rev_cached():
    from bsep_sim.engine.provenance import code_version
    code_version.cache_clear()
    code_version()
    code_version()
    assert code_version.cache_info().hits >= 1


# --- quantity states -------------------------------------------------------------------------------------------------
def test_states_solve_throat_matches_analyze(cfg):
    r = quantities.solve(cfg, {"thrust": {"state": "fixed", "value": 1500.0}, "d_t": {"state": "solve"}, "pc": {"state": "fixed", "value": 5e6}})
    assert r["solved"].keys() == {"d_t"}
    c2 = cfg.model_copy(deep=True)
    c2.operating.pc, c2.chamber.thrust = 5e6, 1500.0
    res = an.analyze(c2.model_copy(update=dict(cooling=None, losses=None)), run_regen=False)
    assert 2 * res.contour.r_t == pytest.approx(r["values"]["d_t"], rel=1e-12)
    assert res.mdot == pytest.approx(r["values"]["mdot"], rel=1e-12)


def test_states_solve_pc_from_thrust_and_throat(cfg):
    r = quantities.solve(cfg, {"thrust": {"state": "fixed", "value": 2000.0}, "d_t": {"state": "fixed", "value": 0.04}, "pc": {"state": "solve"}})
    assert r["values"]["thrust"] == pytest.approx(2000.0, rel=1e-8) and r["values"]["d_t"] == 0.04


def test_states_exit_pressure_sets_eps(cfg):
    r = quantities.solve(cfg, {"pe": {"state": "fixed", "value": 101325.0}, "eps": {"state": "solve"}})
    assert r["values"]["pe"] == pytest.approx(101325.0, rel=1e-6)


def test_states_over_and_under_determined(cfg):
    with pytest.raises(quantities.StateError, match="cannot all hold"):
        quantities.solve(cfg, {"thrust": {"state": "fixed", "value": 1500.0}, "d_t": {"state": "fixed", "value": 0.03}})
    with pytest.raises(quantities.StateError, match="under-determined") as e:
        quantities.solve(cfg, {"thrust": {"state": "solve"}})
    assert "chamber.thrust" in e.value.paths
    with pytest.raises(quantities.StateError, match="both fixed|cannot all hold"):
        quantities.solve(cfg, {"eps": {"state": "fixed", "value": 9.0}, "pe": {"state": "fixed", "value": 1e5}})
    with pytest.raises(quantities.StateError, match="target"):
        quantities.solve(cfg, {"thrust": {"state": "target", "value": 1800.0}})


def test_states_limit_and_range(cfg):
    r = quantities.solve(cfg, {"mdot": {"state": "limit", "max": 0.5}})
    assert r["limits"][0]["ok"] is False
    rs = quantities.range_sweep(cfg, {"pc": {"state": "range", "min": 4e6, "max": 8e6, "n": 4}})
    assert len(rs[0]["rows"]) == 4 and all(x["ok"] for x in rs[0]["rows"])
    assert rs[0]["rows"][0]["isp_sl"] < rs[0]["rows"][-1]["isp_sl"]


# --- tiers ----------------------------------------------------------------------------------------------------------------
def test_tier1_content_and_speed(cfg):
    compute.tier1(cfg)
    t = time.perf_counter()
    r = compute.tier1(cfg)
    ms = (time.perf_counter() - t) * 1e3
    assert ms < 150          # target 50 ms on an idle machine; generous for a busy one
    assert r["perf"]["thrust"] == pytest.approx(3000.0, rel=1e-9)
    assert r["circuits"][0]["printability"]["min_rib"] > 0 and r["feed"]["fuel"]["available_for_jacket"] > 0
    json.loads(jsonio.dumps(r))


def test_tier2_table_vs_direct_and_cache(d):
    c, _ = inputs.validate(inputs.apply_patch(d, {"cooling.0.n_stations": 20}))
    compute.clear_cache()
    a = compute.tier2(c, dict(hand_checks=False))
    b = compute.tier2(c, dict(hand_checks=False, table=False))
    assert a["properties"]["table"] and not b["properties"]["table"]
    assert abs(a["summary"]["T_wg_max"] - b["summary"]["T_wg_max"]) < 1.0
    assert abs(a["summary"]["jacket_dp"] / b["summary"]["jacket_dp"] - 1) < 0.005
    t = time.perf_counter()
    compute.tier2(c, dict(hand_checks=False))
    assert (time.perf_counter() - t) < 0.2          # unchanged march is reused
    c2 = c.model_copy(deep=True)
    c2.feed.p_fuel_delivery -= 1e5
    r = compute.tier2(c2, dict(hand_checks=False))
    assert r["summary"]["fuel_p_margin"] == pytest.approx(a["summary"]["fuel_p_margin"] - 1e5, abs=1.0)


def test_table_check_bounds():
    v = compute.verify_ipa_table(25)
    assert max(v["max_rel"].values()) < 0.03 and v["T_from_h_max_K"] < 0.5


def test_convergence_helper(d):
    c, _ = inputs.validate(inputs.apply_patch(d, {"cooling.0.n_stations": 20}))
    r = compute.convergence(c)
    assert [x["n_stations"] for x in r["rows"]] == [20, 40] and "message" in r and isinstance(r["enough"], bool)


# --- server: REST and WebSocket ------------------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def server():
    import socket
    import uvicorn
    from bsep_sim.server.app import create_app
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    srv = uvicorn.Server(uvicorn.Config(create_app(workers=1), host="127.0.0.1", port=port, log_level="warning", ws_max_size=inputs.MAX_BYTES))
    th = threading.Thread(target=srv.run, daemon=True)
    th.start()
    t0 = time.time()
    while time.time() - t0 < 90:
        try:
            if json.load(urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health"))["ready"] >= 1:
                break
        except Exception:       # noqa: BLE001
            pass
        time.sleep(0.2)         # each request takes a client port, and Windows has about 16,000 of them
    yield port
    srv.should_exit = True
    th.join(10)


def call(port, method, path, body=None, headers=None):
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", method=method, data=None if body is None else json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json", **(headers or {})})
    try:
        r = urllib.request.urlopen(req, timeout=300)
        return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def test_rest_basics(server, d):
    assert call(server, "GET", "/api/schema")[1]["fields"][0]["path"]
    code, j = call(server, "POST", "/api/tier1", dict(config=d))
    assert code == 200 and j["perf"]["thrust"] == pytest.approx(3000.0)
    code, j = call(server, "POST", "/api/validate", dict(config=d, patch={"operating.pc": -1}))
    assert j["ok"] is False and j["errors"][0]["path"] == "operating.pc"
    code, j = call(server, "POST", "/api/resolve", dict(config=d, states={"thrust": {"state": "solve"}}))
    assert code == 422 and j["error"]["code"] == "states"
    code, j = call(server, "POST", "/api/task/fire", dict(config=d, params=dict(setting={})))
    assert code == 422 and j["error"]["code"] == "invalid_input"
    assert call(server, "GET", "/api/designs/..%2Fconfigs%2Fe4_like")[0] == 404


def test_rest_designs_roundtrip(server, d):
    n = "zz_test_design"
    try:
        assert call(server, "PUT", f"/api/designs/{n}", dict(config=d))[0] == 200
        assert call(server, "POST", f"/api/designs/{n}/duplicate", dict(to=n + "_b"))[0] == 200
        assert call(server, "POST", f"/api/designs/{n}_b/rename", dict(to=n + "_c"))[0] == 200
        assert call(server, "GET", f"/api/designs/{n}_c")[1]["config"]["name"] == n + "_c"      # the name inside follows the file
        assert call(server, "PUT", "/api/designs/..bad", dict(config=d))[0] == 422
    finally:
        for s in ("", "_b", "_c"):
            (inputs.DESIGNS / f"{n}{s}.yaml").unlink(missing_ok=True)
            shutil.rmtree(inputs.DESIGNS / ".history" / f"{n}{s}", ignore_errors=True)


def test_host_and_origin_refused(server, d):
    assert call(server, "GET", "/api/health", headers={"Host": "evil.example"})[0] == 403
    assert call(server, "GET", "/api/health", headers={"Origin": "http://evil.example"})[0] == 403


async def _collect(port, msgs, until, timeout=120):
    out = []
    async with websockets.connect(f"ws://127.0.0.1:{port}/ws", origin=f"http://127.0.0.1:{port}", max_size=2 ** 24) as ws:
        await ws.recv()
        t0 = time.time()
        for m in msgs:
            await ws.send(json.dumps(m))
        while time.time() - t0 < timeout:
            m = json.loads(await asyncio.wait_for(ws.recv(), timeout))
            out.append((time.time() - t0, m))
            if until(m):
                break
    return out


def test_ws_tiers_and_version(server, d):
    d2 = inputs.apply_patch(d, {"cooling.0.n_stations": 30})
    out = asyncio.run(_collect(server, [dict(type="patch", v=7, config=d2, options=dict(hand_checks=False))], lambda m: m["type"] in ("tier2", "error")))
    types = [m["type"] for _, m in out]
    assert types[0] == "tier1" and "tier2" in types and {m["v"] for _, m in out} == {7}
    t2 = next(m for _, m in out if m["type"] == "tier2")
    assert t2["stage"] == "full" and t2["data"]["summary"]["T_wg_max"] > 500


def test_ws_newer_patch_cancels_older(server, d):
    d2 = inputs.apply_patch(d, {"cooling.0.n_stations": 400})
    msgs = [dict(type="patch", v=1, config=d2, options=dict(hand_checks=False, preview=False)),
            dict(type="patch", v=2, patch={"cooling.0.n_stations": 25}, options=dict(hand_checks=False, preview=False))]
    out = asyncio.run(_collect(server, msgs, lambda m: m["type"] == "tier2" and m["v"] == 2))
    t2 = [m["v"] for _, m in out if m["type"] == "tier2"]
    assert t2 == [2]


@pytest.mark.parametrize("msg, says", [
    (dict(states={"of": {"state": "fixed", "value": 100.0}}), "CEA returned no solution"),      # the first three got no answer at all (#10)
    (dict(states={"eps": {"state": "fixed", "value": 5000.0}}), "far outside its usual range"),
    (dict(states={"pc": {"state": "fixed", "value": 1000.0}}), "far outside its usual range"),
    (dict(states={"d_t": {"state": "fixed", "value": 1e300}}), "far outside its usual range"),
    (dict(states=3), "quantity states"),
    (dict(patch={"chamber.eps.x": 1}), "has no fields"),
    (dict(options=[1]), "expected an object"),
    (dict(options=dict(limits={"l_star": {"min": "a"}})), "expected a number"),
    (dict(preset="no_such_preset"), ""),
])
def test_ws_answers_every_patch_and_stays_open(server, d, msg, says):
    """An input the model has no answer for is reported, and the same socket then serves the next good input."""
    msgs = [dict(type="patch", v=1, **dict(dict(config=d) if "preset" not in msg else {}, **msg))]
    out = asyncio.run(_collect(server, msgs, lambda m: m.get("v") == 1, timeout=30))
    m = out[-1][1]
    assert m["type"] in ("validation", "error"), m
    text = m["error"]["message"] if m["type"] == "error" else m["errors"][0]["message"]
    assert text and says.lower() in text.lower() and (m["type"] == "validation" or m["error"]["code"] != "server"), m
    msgs.append(dict(type="patch", v=2, config=d, states={}, options=dict(tier2=False)))
    out = asyncio.run(_collect(server, msgs, lambda m: m.get("v") == 2, timeout=30))
    assert out[-1][1]["type"] == "tier1"


NOZZLE_INPUTS = {"chamber.eps": (1.0001, 1e4), "chamber.contraction": (1.0001, 1e4), "chamber.l_star": (0.01, 1e300), "chamber.theta_conv_deg": (0.01, 89.99),
                 "chamber.r_cu_over_rt": (0.0, 100.0), "chamber.r1_over_rt": (0.0, 100.0), "chamber.r2_over_rt": (0.0, 1e300), "chamber.theta_n_deg": (0.1, 120.0),
                 "chamber.theta_e_deg": (0.01, 89.0), "chamber.l_frac": (0.01, 1.2), "chamber.alpha_deg": (1e-300, 90.0), "chamber.thrust": (1e-9, 1e300),
                 "chamber.moc_gamma": (1.0, 1.7), "chamber.lambda_div": (1e-9, 1.1), "operating.p_amb": (1e-300, 1e9), "operating.pc": (1.0, 1e300)}
CONTOURS = {"parabola": {}, "cone": {"chamber.alpha_deg": 15.0}, "tic": {}}


@pytest.mark.parametrize("contour", CONTOURS)
def test_nozzle_inputs_at_limits_and_invalid_give_results_or_a_message(d, contour):
    """Every Nozzle and chamber input, for each contour option: a complete result or a message, never a server fault (#10)."""
    from bsep_sim.server import app
    base = inputs.apply_patch(d, {"cooling": None, "chamber.divergent": contour, **CONTOURS[contour]})
    for path, ends in NOZZLE_INPUTS.items():
        for v in (*ends, None, "", "abc", [], {}, float("nan"), float("inf"), -1.0, 0.0):
            try:
                cfg, errs = inputs.validate(inputs.apply_patch(base, {path: v}))
                if cfg is None:
                    assert errs and all(e["message"] for e in errs), (path, v)
                    continue
                r = json.loads(jsonio.dumps(compute.tier1(cfg)))
            except Exception as e:      # noqa: BLE001 - sorted by the server's own rule
                code, body = app.classify(e)
                assert code == 422 and body["error"]["message"], (path, v, e)
                continue
            gaps = [k for k in ("isp_sl", "cstar", "thrust", "mdot", "pe") if r["perf"][k] is None]
            assert not gaps and len(r["geometry"]["contour_x_mm"]) > 10 and None not in r["geometry"]["contour_r_mm"], (path, v, gaps)


@pytest.mark.parametrize("contour", CONTOURS)
def test_extreme_chamber_lengths_name_the_input(d, contour):
    """L* of 1e300 m merged the whole throat into one point and the server failed with an IndexError."""
    base = inputs.apply_patch(d, {"cooling": None, "chamber.divergent": contour, **CONTOURS[contour]})

    def run(v):
        cfg, errs = inputs.validate(inputs.apply_patch(base, {"chamber.l_star": v}))
        assert cfg is not None, errs
        return compute.tier1(cfg)

    for v in (1e-300, 1e-3, 0.05, 1e5, 1e8, 1e16, 1e300, 1.7e308):
        with pytest.raises(ValueError, match=r"chamber\.l_star.* too (short|long)"):
            run(v)
    usual = run(1.0)
    for v in (0.3, 10.0, 1000.0):
        r = run(v)
        assert r["geometry"]["l_star"] == pytest.approx(v, rel=1e-3)
        assert r["perf"]["pe_over_psep"] == pytest.approx(usual["perf"]["pe_over_psep"], rel=1e-9)
        assert sum(x > 0 for x in r["geometry"]["contour_x_mm"]) == sum(x > 0 for x in usual["geometry"]["contour_x_mm"])


@pytest.mark.parametrize("path,value,names", [("operating.pc", 1e30, "operating.pc"), ("chamber.thrust", 1e-9, "chamber.thrust"), ("chamber.thrust", 1e30, "chamber.thrust"),
                                               ("chamber.r_t", 1e-12, "chamber.r_t"), ("chamber.r_t", 1e6, "chamber.r_t")])
def test_an_input_that_leaves_no_throat_to_draw_is_named(d, path, value, names):
    """operating.pc = 1e30 was answered with "L* of 1 m is too long"."""
    cfg, errs = inputs.validate(inputs.apply_patch(d, {"cooling": None, path: value, **({"chamber.thrust": None} if path == "chamber.r_t" else {})}))
    assert cfg is not None, errs
    with pytest.raises(ValueError, match="throat radius") as e:
        compute.tier1(cfg)
    assert names in str(e.value) and "L*" not in str(e.value)


def test_ws_validation_and_states_errors(server, d):
    out = asyncio.run(_collect(server, [dict(type="patch", v=1, config=d, patch={"operating.pc": -5})], lambda m: m["type"] in ("validation", "tier1")))
    assert out[-1][1]["type"] == "validation" and out[-1][1]["errors"][0]["path"] == "operating.pc"
    out = asyncio.run(_collect(server, [dict(type="patch", v=1, config=d, states={"thrust": {"state": "solve"}})], lambda m: m["type"] in ("validation", "tier1")))
    assert out[-1][1]["code"] == "states"
    out = asyncio.run(_collect(server, [dict(type="patch", v=1, config=d, states={"thrust": {"state": "fixed", "value": 1500.0}, "d_t": {"state": "solve"}},
                                              options=dict(tier2=False))], lambda m: m["type"] in ("validation", "tier1")))
    q = out[-1][1]["data"]["quantities"]
    assert q["solved"]["d_t"] > 0 and out[-1][1]["data"]["perf"]["thrust"] == pytest.approx(1500.0)


def test_code_stamp_never_walks_the_tree_in_the_caller_twice(monkeypatch):
    """The walk took seconds on an external drive and ran on the event loop, so every solve waited for it."""
    release = threading.Event()

    def slow_walk():
        release.wait(10.0)
        return 2.0

    monkeypatch.setattr(workers, "_stamp_cache", [time.monotonic() - 60.0, 1.0])
    monkeypatch.setattr(workers, "_walk_stamp", slow_walk)
    start = time.monotonic()
    assert workers.code_stamp() == 1.0
    assert time.monotonic() - start < 1.0
    release.set()
    for _ in range(100):
        if workers._stamp_cache[1] == 2.0:
            break
        time.sleep(0.02)
    assert workers.code_stamp() == 2.0


def test_the_version_is_named_by_the_server_and_the_command_line(server, capsys):
    from bsep_sim import cli
    from bsep_sim.engine.provenance import code_version
    code, j = call(server, "GET", "/api/health")
    assert code == 200 and j["version"].startswith(code_version()["version"])
    assert cli.main(["--version"]) == 0 and capsys.readouterr().out.strip() == "bsep " + j["version"]
